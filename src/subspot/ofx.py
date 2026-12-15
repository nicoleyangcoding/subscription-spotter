"""Read OFX and QFX statement downloads."""

from __future__ import annotations

import datetime as dt
import html
import re
from pathlib import Path

from .load import LoadError, Transaction, parse_amount

# OFX 1 is SGML, where <NAME>SHOP needs no closing tag. OFX 2 is XML. Matching up to the next tag
# or line end reads both.
_ENTRY = re.compile(r"<STMTTRN>(.*?)(?=</STMTTRN>|<STMTTRN>|</BANKTRANLIST>|\Z)", re.IGNORECASE | re.DOTALL)
_FIELD = re.compile(r"<(DTPOSTED|TRNAMT|NAME|MEMO)>([^<\r\n]*)", re.IGNORECASE)
_ENTITY = re.compile(r"&#?\w+;")


def is_ofx(path: str | Path) -> bool:
    """Go by the content, because some banks name these files .txt or .qbo."""
    try:
        with open(path, "rb") as f:
            start = f.read(512)
    except FileNotFoundError:
        return False
    text = start.decode("utf-8-sig", errors="replace").lstrip().upper()
    return text.startswith(("OFXHEADER", "<?XML", "<?OFX", "<OFX>"))


def _fields(entry: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for tag, value in _FIELD.findall(entry):
        value = _ENTITY.sub(lambda m: html.unescape(m[0]), value)
        fields.setdefault(tag.upper(), " ".join(value.split()))
    return fields


def read_ofx(path: str | Path, charges_positive: bool | None = None) -> list[Transaction]:
    raw = Path(path).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")

    transactions = []
    for entry in _ENTRY.findall(text):
        fields = _fields(entry)
        description = fields.get("NAME") or fields.get("MEMO")
        amount = parse_amount(fields.get("TRNAMT", ""))
        if not description or not amount:
            continue
        try:
            # The time and time zone after the first 8 digits are optional.
            day = dt.datetime.strptime(fields.get("DTPOSTED", "")[:8], "%Y%m%d").date()
        except ValueError:
            continue
        # The format defines money out as negative, for cards as well as bank accounts.
        transactions.append(Transaction(day, description, amount if charges_positive else -amount))

    if not transactions:
        raise LoadError(f"{path}: no transactions could be read")
    return transactions
