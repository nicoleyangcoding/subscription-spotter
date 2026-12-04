"""Write the results as a single HTML file that opens in any browser."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from html import escape

from .detect import Subscription

STYLE = """
body { font: 15px/1.5 -apple-system, "Segoe UI", Roboto, sans-serif; color: #1f2328;
  max-width: 960px; margin: 2rem auto; padding: 0 1rem; }
h1 { font-size: 1.6rem; margin-bottom: 0.2rem; }
h2 { font-size: 1.15rem; margin-top: 2rem; }
.muted { color: #656d76; }
.totals { display: flex; gap: 1rem; flex-wrap: wrap; margin: 1.2rem 0; }
.totals div { border: 1px solid #d0d7de; border-radius: 8px; padding: 0.6rem 1rem; }
.totals strong { display: block; font-size: 1.3rem; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: 0.4rem 0.6rem; border-bottom: 1px solid #d0d7de; }
th { font-size: 0.8rem; text-transform: uppercase; color: #656d76; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
tr.up td { background: #fff8c5; }
@media (prefers-color-scheme: dark) {
  body { background: #0d1117; color: #e6edf3; }
  .muted, th { color: #8d96a0; }
  .totals div, th, td { border-color: #30363d; }
  tr.up td { background: #3b2f00; }
}
""".strip()


def _money(value: Decimal, symbol: str) -> str:
    return f"{symbol}{value:,.2f}"


def _table(subs: list[Subscription], symbol: str, income: bool) -> str:
    who, when, what = ("From", "Last payment", "amount") if income else ("Merchant", "Last charge", "price")
    rows = []
    for s in subs:
        note = ""
        up = False
        if s.price_changed:
            up = s.amount > s.previous_amount
            note = f"{what} {'up' if up else 'down'} from {_money(s.previous_amount, symbol)}"
        css = ' class="up"' if up and not income else ""
        rows.append(
            f"<tr{css}><td>{escape(s.name)}</td><td>{escape(s.frequency.label)}</td>"
            f'<td class="num">{escape(_money(s.amount, symbol))}</td>'
            f'<td class="num">{escape(_money(s.per_year, symbol))}</td>'
            f"<td>{s.last.isoformat()}</td><td>{escape(note)}</td></tr>"
        )
    return (
        f"<table><thead><tr><th>{who}</th><th>Every</th>"
        f'<th class="num">Amount</th><th class="num">Per year</th>'
        f"<th>{when}</th><th>Note</th></tr></thead>\n<tbody>\n" + "\n".join(rows) + "\n</tbody></table>"
    )


def _section(title: str, subs: list[Subscription], symbol: str, income: bool = False) -> str:
    return f"<h2>{escape(title)}</h2>\n{_table(subs, symbol, income)}"


def page(
    subs: list[Subscription],
    symbol: str,
    first: dt.date,
    last: dt.date,
    transactions: int,
    income: list[Subscription] | None = None,
) -> str:
    active = [s for s in subs if s.active]
    ended = [s for s in subs if not s.active]
    total = sum((s.per_year for s in active), Decimal(0))
    raised = [s for s in active if s.price_changed and s.amount > s.previous_amount]

    body = [
        "<h1>Recurring charges</h1>",
        f'<p class="muted">From {transactions} transactions, {first} to {last}. '
        "Made offline by subscription-spotter.</p>",
    ]
    if active:
        noun = "recurring charge" if len(active) == 1 else "recurring charges"
        body.append(
            '<div class="totals">'
            f"<div><strong>{len(active)}</strong>{noun}</div>"
            f"<div><strong>{escape(_money(total, symbol))}</strong>per year</div>"
            f"<div><strong>{escape(_money(total / 12, symbol))}</strong>per month</div>"
            "</div>"
        )
        if raised:
            names = ", ".join(escape(s.name) for s in raised)
            body.append(f"<p>Price increases: {names}.</p>")
        body.append(_section("Active", active, symbol))
    elif not subs:
        body.append(
            "<p>No recurring charges found. A statement covering 3 months or more gives the best results.</p>"
        )
    if ended:
        body.append(_section("Possibly cancelled (no recent charge)", ended, symbol))
    if income is not None:
        coming = [s for s in income if s.active]
        stopped = [s for s in income if not s.active]
        if coming:
            body.append(_section("Recurring income", coming, symbol, income=True))
        if stopped:
            body.append(_section("Stopped income (no recent payment)", stopped, symbol, income=True))
        if not income:
            body.append("<h2>Recurring income</h2>\n<p>No recurring income found.</p>")

    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>Recurring charges</title>\n"
        f"<style>\n{STYLE}\n</style>\n</head>\n<body>\n" + "\n".join(body) + "\n</body>\n</html>\n"
    )
