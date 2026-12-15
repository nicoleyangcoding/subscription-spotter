from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal
from pathlib import Path

import pytest

from subspot.cli import main
from subspot.load import LoadError, read_csv
from subspot.ofx import is_ofx, read_ofx

SAMPLE = Path(__file__).parent.parent / "examples" / "sample-statement.csv"

SGML = """OFXHEADER:100
DATA:OFXSGML
VERSION:102
ENCODING:USASCII
CHARSET:1252

<OFX>
<BANKMSGSRSV1><STMTTRNRS><STMTRS>
<CURDEF>USD
<BANKTRANLIST>
<DTSTART>20260101
<DTEND>20260131
<STMTTRN>
<TRNTYPE>DEBIT
<DTPOSTED>20260103120000[-5:EST]
<TRNAMT>-17.99
<FITID>1
<NAME>STREAMFLIX
<MEMO>Card 1234
</STMTTRN>
<STMTTRN>
<TRNTYPE>CREDIT
<DTPOSTED>20260115
<TRNAMT>+1500.00
<FITID>2
<MEMO>PAYROLL   SMITH &amp; CO
</STMTTRN>
</BANKTRANLIST>
</STMTRS></STMTTRNRS></BANKMSGSRSV1>
</OFX>
"""

XML = (
    '<?xml version="1.0" encoding="UTF-8"?><?OFX OFXHEADER="200" VERSION="211"?>'
    "<OFX><CREDITCARDMSGSRSV1><BANKTRANLIST>"
    "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20260209</DTPOSTED><TRNAMT>-2.99</TRNAMT>"
    "<PAYEE><NAME>Café Cloudbox</NAME><CITY>Springfield</CITY></PAYEE></STMTTRN>"
    "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20260210</DTPOSTED><TRNAMT>-39.00</TRNAMT>"
    "<NAME>PULSE FITNESS</NAME></STMTTRN>"
    "</BANKTRANLIST></CREDITCARDMSGSRSV1></OFX>"
)


def _write(tmp_path: Path, name: str, text: str, encoding: str = "utf-8") -> Path:
    path = tmp_path / name
    path.write_bytes(text.encode(encoding))
    return path


def _statement(rows: list[tuple[dt.date, str, Decimal]]) -> str:
    entries = ""
    for day, name, amount in rows:
        name = name.replace("&", "&amp;")
        entries += f"<STMTTRN>\n<DTPOSTED>{day:%Y%m%d}\n<TRNAMT>{amount}\n<NAME>{name}\n</STMTTRN>\n"
    return f"OFXHEADER:100\n\n<OFX>\n<BANKTRANLIST>\n{entries}</BANKTRANLIST>\n</OFX>\n"


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_reads_sgml_without_closing_tags(tmp_path, newline):
    txs = read_ofx(_write(tmp_path, "jan.ofx", SGML.replace("\n", newline)))
    assert [(t.date, t.description, t.amount) for t in txs] == [
        (dt.date(2026, 1, 3), "STREAMFLIX", Decimal("17.99")),
        (dt.date(2026, 1, 15), "PAYROLL SMITH & CO", Decimal("-1500.00")),
    ]


def test_reads_xml_on_one_line(tmp_path):
    txs = read_ofx(_write(tmp_path, "card.qfx", XML))
    assert [(t.date, t.description, t.amount) for t in txs] == [
        (dt.date(2026, 2, 9), "Café Cloudbox", Decimal("2.99")),
        (dt.date(2026, 2, 10), "PULSE FITNESS", Decimal("39.00")),
    ]


def test_windows_1252_text(tmp_path):
    path = _write(tmp_path, "old.ofx", SGML.replace("STREAMFLIX", "CAFÉ"), "cp1252")
    assert read_ofx(path)[0].description == "CAFÉ"


def test_charges_positive_override(tmp_path):
    path = _write(tmp_path, "odd.ofx", SGML.replace("-17.99", "17.99"))
    assert read_ofx(path, charges_positive=True)[0].amount == Decimal("17.99")


def test_skips_broken_entries_and_reports_empty_files(tmp_path):
    path = _write(tmp_path, "part.ofx", SGML.replace("20260103120000[-5:EST]", "soon"))
    assert [t.date for t in read_ofx(path)] == [dt.date(2026, 1, 15)]
    with pytest.raises(LoadError, match="no transactions"):
        read_ofx(_write(tmp_path, "empty.ofx", "OFXHEADER:100\n\n<OFX>\n</OFX>\n"))


def test_is_ofx_goes_by_content(tmp_path):
    assert is_ofx(_write(tmp_path, "download.txt", SGML))
    assert is_ofx(_write(tmp_path, "bom.ofx", "﻿\n" + XML))
    assert not is_ofx(_write(tmp_path, "a.csv", "Date,Description,Amount\n2026-01-01,<OFX>,-1\n"))
    assert not is_ofx(tmp_path / "missing.ofx")


def test_same_results_as_the_csv_sample(tmp_path, capsys):
    rows = [(t.date, t.description, -t.amount) for t in read_csv(SAMPLE)]
    path = _write(tmp_path, "sample.qfx", _statement(rows))
    assert main([str(SAMPLE), "--format", "json", "--include-income"]) == 0
    expected = json.loads(capsys.readouterr().out)
    assert main([str(path), "--format", "json", "--include-income"]) == 0
    assert json.loads(capsys.readouterr().out) == expected


def test_csv_and_ofx_together(tmp_path, capsys):
    day = dt.date(2026, 1, 3)
    rows = [(day.replace(month=m), "STREAMFLIX", Decimal("-17.99")) for m in (1, 2)]
    ofx = _write(tmp_path, "early.ofx", _statement(rows))
    text = "Date,Description,Amount\n2026-03-03,STREAMFLIX,-17.99\n2026-04-03,STREAMFLIX,-17.99\n"
    later = _write(tmp_path, "late.csv", text)
    assert main([str(ofx), str(later), "--format", "json"]) == 0
    (sub,) = json.loads(capsys.readouterr().out)
    assert (sub["name"], sub["charges_seen"]) == ("Streamflix", 4)
