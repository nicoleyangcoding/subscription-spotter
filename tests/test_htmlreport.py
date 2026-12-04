from __future__ import annotations

import datetime as dt
from decimal import Decimal
from pathlib import Path

from subspot.cli import main
from subspot.detect import FREQUENCIES, Subscription
from subspot.htmlreport import page

SAMPLE = Path(__file__).parent.parent / "examples" / "sample-statement.csv"
FREQ = {f.label: f for f in FREQUENCIES}
FIRST, LAST = dt.date(2026, 1, 1), dt.date(2026, 9, 30)


def sub(name: str, amount: str = "9.99", previous: str | None = None, active: bool = True) -> Subscription:
    return Subscription(
        name=name,
        frequency=FREQ["month"],
        amount=Decimal(amount),
        previous_amount=Decimal(previous) if previous else None,
        first=FIRST,
        last=dt.date(2026, 9, 3),
        count=9,
        active=active,
    )


def test_page_totals_sections_and_price_increase():
    text = page([sub("Streamflix", "17.99", "15.99"), sub("Gamehub", active=False)], "$", FIRST, LAST, 120)
    assert text.startswith("<!DOCTYPE html>") and text.endswith("</html>\n")
    assert "From 120 transactions, 2026-01-01 to 2026-09-30." in text
    assert "<strong>1</strong>recurring charge<" in text
    assert "<strong>$215.88</strong>per year" in text
    assert '<tr class="up"><td>Streamflix</td>' in text and "price up from $15.99" in text
    assert "Possibly cancelled" in text and "Gamehub" in text
    assert "Recurring income" not in text


def test_page_escapes_text_and_loads_nothing():
    text = page([sub('<script>alert("x")</script> & Co')], "<b>", FIRST, LAST, 10)
    assert "<script>" not in text and "<b>" not in text
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; Co" in text
    assert "http" not in text and "src=" not in text


def test_page_empty_and_income():
    text = page([], "$", FIRST, LAST, 5, income=[])
    assert "No recurring charges found" in text and "No recurring income found" in text
    text = page([], "$", FIRST, LAST, 5, income=[sub("Payroll", "2000"), sub("Old job", active=False)])
    assert "<th>From</th>" in text and "Payroll" in text
    assert "Stopped income" in text and "Old job" in text


def test_cli_html(tmp_path, capsys):
    out = tmp_path / "report.html"
    assert main([str(SAMPLE), "--html", str(out), "--include-income"]) == 0
    captured = capsys.readouterr()
    assert "Wrote the report to" in captured.err and "Read " in captured.out
    text = out.read_text(encoding="utf-8")
    assert "Streamflix" in text and "Recurring income" in text


def test_cli_html_unwritable(tmp_path, capsys):
    assert main([str(SAMPLE), "--html", str(tmp_path / "missing" / "r.html")]) == 2
    assert "can't write" in capsys.readouterr().err
