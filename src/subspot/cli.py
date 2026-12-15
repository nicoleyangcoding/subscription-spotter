"""subspot command line."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from decimal import Decimal, InvalidOperation

from . import __version__
from .compare import Changes, compare, read_previous
from .detect import Subscription, find_subscriptions
from .htmlreport import page
from .load import Columns, LoadError, Transaction, read_csv, read_renames
from .ofx import is_ofx, read_ofx
from .renewals import ics


def money(value: Decimal, symbol: str) -> str:
    return f"{symbol}{value:,.2f}"


def _note(sub: Subscription, symbol: str, income: bool = False) -> str:
    if sub.price_changed:
        direction = "up" if sub.amount > sub.previous_amount else "down"
        what = "amount" if income else "price"
        return f"{what} {direction} from {money(sub.previous_amount, symbol)}"
    return ""


def table(subs: list[Subscription], symbol: str, income: bool = False) -> str:
    if income:
        head = ("FROM", "EVERY", "AMOUNT", "PER YEAR", "LAST PAYMENT", "NOTE")
    else:
        head = ("MERCHANT", "EVERY", "AMOUNT", "PER YEAR", "LAST CHARGE", "NOTE")
    rows = [
        (
            s.name,
            s.frequency.label,
            money(s.amount, symbol),
            money(s.per_year, symbol),
            s.last.isoformat(),
            _note(s, symbol, income),
        )
        for s in subs
    ]
    widths = [max(len(r[i]) for r in (head, *rows)) for i in range(len(head))]
    right = {2, 3}
    lines = []
    for row in (head, *rows):
        cells = [c.rjust(widths[i]) if i in right else c.ljust(widths[i]) for i, c in enumerate(row)]
        lines.append("  ".join(cells).rstrip())
    return "\n".join(lines)


def report(subs: list[Subscription], symbol: str) -> str:
    active = [s for s in subs if s.active]
    ended = [s for s in subs if not s.active]
    if not subs:
        return "No recurring charges found. A statement covering 3 months or more gives the best results."
    parts = []
    if active:
        total = sum((s.per_year for s in active), Decimal(0))
        noun = "recurring charge" if len(active) == 1 else "recurring charges"
        parts += [
            table(active, symbol),
            "",
            f"{len(active)} {noun}, about {money(total, symbol)} per year "
            f"({money(total / 12, symbol)} per month).",
        ]
    if ended:
        parts += ["", "Possibly cancelled (no recent charge):", table(ended, symbol)]
    raised = [s for s in active if s.price_changed and s.amount > s.previous_amount]
    if raised:
        parts += ["", f"Price increases: {', '.join(s.name for s in raised)}."]
    return "\n".join(parts)


def income_report(income: list[Subscription], symbol: str) -> str:
    if not income:
        return "No recurring income found."
    active = [s for s in income if s.active]
    stopped = [s for s in income if not s.active]
    parts = ["Recurring income:"]
    if active:
        total = sum((s.per_year for s in active), Decimal(0))
        noun = "payment" if len(active) == 1 else "payments"
        parts += [
            table(active, symbol, income=True),
            "",
            f"{len(active)} recurring {noun} in, about {money(total, symbol)} per year "
            f"({money(total / 12, symbol)} per month).",
        ]
    if stopped:
        parts += ["", "Stopped (no recent payment):", table(stopped, symbol, income=True)]
    return "\n".join(parts)


def changes_report(changes: Changes, symbol: str, source: str) -> str:
    if not changes:
        return f"No changes since {source}."
    parts = [f"Since {source}:"]
    for s in changes.new:
        parts.append(f"  new      {s.name}, {money(s.amount, symbol)} every {s.frequency.label}")
    for name in changes.gone:
        parts.append(f"  gone     {name}")
    for s, before in changes.repriced:
        parts.append(f"  price    {s.name}, {money(before, symbol)} -> {money(s.amount, symbol)}")
    return "\n".join(parts)


def as_rows(subs: list[Subscription], kind: str | None = None) -> list[dict[str, object]]:
    return [
        {
            **({"kind": kind} if kind else {}),
            "name": s.name,
            "every": s.frequency.label,
            "amount": str(s.amount),
            "per_year": str(s.per_year),
            "previous_amount": str(s.previous_amount) if s.previous_amount is not None else None,
            "first_charge": s.first.isoformat(),
            "last_charge": s.last.isoformat(),
            "next_expected": s.next_expected.isoformat() if s.active else None,
            "charges_seen": s.count,
            "active": s.active,
        }
        for s in subs
    ]


def iso_date(text: str) -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a date like 2026-01-31, got {text!r}") from None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="subspot",
        description="Find recurring charges in bank or card exports. Runs offline; nothing is uploaded.",
        epilog=(
            "Examples:\n"
            "  subspot transactions.csv\n"
            "  subspot jan-jun.csv jul-dec.csv --currency EUR\n"
            "  subspot checking.ofx card.qfx\n"
            "  subspot transactions.csv --since 2026-01-01\n"
            "  subspot transactions.csv --include-income\n"
            "  subspot transactions.csv --rename renames.txt\n"
            "  subspot transactions.csv --ics renewals.ics\n"
            "  subspot transactions.csv --html report.html\n"
            "  subspot transactions.csv --format json > june.json\n"
            "  subspot newer.csv --compare june.json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("files", nargs="+", help="one or more CSV, OFX or QFX exports")
    parser.add_argument("--format", choices=["table", "csv", "json"], default="table")
    parser.add_argument("--currency", default="$", help="symbol to show before amounts (default: $)")
    parser.add_argument(
        "--ignore", action="append", default=[], metavar="TEXT", help="skip descriptions containing TEXT"
    )
    parser.add_argument("--min-amount", default="0", metavar="N", help="ignore charges smaller than N")
    parser.add_argument(
        "--since", type=iso_date, metavar="DATE", help="only use transactions on or after DATE (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--include-income", action="store_true", help="also list recurring money in, like paychecks"
    )
    parser.add_argument(
        "--rename",
        metavar="FILE",
        help='file of "DESCRIPTION TEXT -> Name" lines to name merchants yourself',
    )

    parser.add_argument("--ics", metavar="FILE", help="also write expected renewals to an .ics calendar file")
    parser.add_argument("--html", metavar="FILE", help="also write the results as a single HTML page")
    parser.add_argument(
        "--compare",
        metavar="FILE",
        help="show new, gone and repriced charges since an earlier run saved with --format json",
    )

    cols = parser.add_argument_group("column and format overrides (normally detected automatically)")
    cols.add_argument("--date-col", metavar="NAME")
    cols.add_argument("--desc-col", metavar="NAME")
    cols.add_argument("--amount-col", metavar="NAME")
    cols.add_argument("--debit-col", metavar="NAME")
    cols.add_argument("--credit-col", metavar="NAME")
    cols.add_argument("--date-format", metavar="FMT", help="strptime format, e.g. %%d/%%m/%%Y")
    cols.add_argument("--dayfirst", action="store_true", help="read 03/04/2026 as 3 April")
    sign = cols.add_mutually_exclusive_group()
    sign.add_argument("--charges-positive", action="store_true", help="spending is shown as positive numbers")
    sign.add_argument("--charges-negative", action="store_true", help="spending is shown as negative numbers")
    parser.add_argument("--version", action="version", version=f"subspot {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        min_amount = Decimal(args.min_amount)
    except InvalidOperation:
        parser.error("--min-amount must be a number")

    columns = None
    if args.date_col or args.desc_col or args.amount_col or args.debit_col:
        if not (args.date_col and args.desc_col and (args.amount_col or args.debit_col)):
            parser.error("when naming columns, give --date-col, --desc-col and --amount-col (or --debit-col)")
        columns = Columns(args.date_col, args.desc_col, args.amount_col, args.debit_col, args.credit_col)
    charges_positive = True if args.charges_positive else False if args.charges_negative else None

    transactions = []
    renames = None
    previous = None
    try:
        if args.compare:
            previous = read_previous(args.compare)
        if args.rename:
            renames = read_renames(args.rename)
        for path in args.files:
            if is_ofx(path):
                transactions += read_ofx(path, charges_positive)
                continue
            transactions += read_csv(
                path,
                columns=columns,
                date_format=args.date_format,
                dayfirst=True if args.dayfirst else None,
                charges_positive=charges_positive,
            )
    except LoadError as exc:
        print(f"subspot: {exc}", file=sys.stderr)
        return 2

    if args.since:
        transactions = [t for t in transactions if t.date >= args.since]
        if not transactions:
            print(f"subspot: no transactions on or after {args.since}", file=sys.stderr)
            return 2

    subs = find_subscriptions(transactions, tuple(args.ignore), min_amount, renames)
    income: list[Subscription] = []
    if args.include_income:
        money_in = [Transaction(t.date, t.description, -t.amount) for t in transactions if t.amount < 0]
        income = find_subscriptions(money_in, tuple(args.ignore), min_amount, renames)

    if args.ics:
        try:
            with open(args.ics, "w", encoding="utf-8", newline="") as f:
                f.write(ics(subs, args.currency))
        except OSError as exc:
            print(f"subspot: can't write {args.ics}: {exc.strerror}", file=sys.stderr)
            return 2
        count = sum(1 for s in subs if s.active)
        noun = "renewal" if count == 1 else "renewals"
        print(f"Wrote {count} {noun} to {args.ics}.", file=sys.stderr)

    first = min(t.date for t in transactions)
    last = max(t.date for t in transactions)
    if args.html:
        text = page(
            subs, args.currency, first, last, len(transactions), income if args.include_income else None
        )
        try:
            with open(args.html, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as exc:
            print(f"subspot: can't write {args.html}: {exc.strerror}", file=sys.stderr)
            return 2
        print(f"Wrote the report to {args.html}.", file=sys.stderr)

    changes = compare(subs, previous) if previous is not None else None
    if changes is not None and args.format != "table":
        print(changes_report(changes, args.currency, args.compare), file=sys.stderr)

    if args.include_income:
        rows = as_rows(subs, "charge") + as_rows(income, "income")
    else:
        rows = as_rows(subs)
    if args.format == "json":
        print(json.dumps(rows, indent=2))
    elif args.format == "csv":
        writer = csv.DictWriter(
            sys.stdout, fieldnames=list(rows[0]) if rows else ["name"], lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)
    else:
        print(f"Read {len(transactions)} transactions from {first} to {last}.\n")
        print(report(subs, args.currency))
        if args.include_income:
            print()
            print(income_report(income, args.currency))
        if changes is not None:
            print()
            print(changes_report(changes, args.currency, args.compare))
    return 0


if __name__ == "__main__":
    sys.exit(main())
