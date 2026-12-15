# subscription-spotter

Find the recurring charges hiding in your bank statement, without giving anyone your bank login.

Export your transactions as a CSV, OFX or QFX file, run one command, and see every subscription, what it costs per year, and which ones quietly went up in price. Everything runs on your computer. Nothing is uploaded.

```
$ subspot examples/sample-statement.csv
Read 257 transactions from 2025-10-01 to 2026-09-29.

MERCHANT            EVERY     AMOUNT    PER YEAR  LAST CHARGE  NOTE
Maple Court Apts    month  $1,850.00  $22,200.00  2026-09-01
City Power & Light  month     $64.20     $770.40  2026-09-18
Pulse Fitness Club  month     $39.00     $468.00  2026-09-14
Streamflix          month     $17.99     $215.88  2026-09-03   price up from $15.49
Newsdaily           year     $129.00     $129.00  2026-09-29   price up from $119.00
Cloudbox Storage    month      $2.99      $35.88  2026-09-09

6 recurring charges, about $23,819.16 per year ($1,984.93 per month).

Possibly cancelled (no recent charge):
MERCHANT      EVERY  AMOUNT  PER YEAR  LAST CHARGE  NOTE
Gamehub Plus  month   $9.99   $119.88  2026-05-21

Price increases: Streamflix, Newsdaily.
```

## Quick start

Requires Python 3.9 or newer.

```bash
pipx install git+https://github.com/nicoleyangcoding/subscription-spotter
subspot transactions.csv
```

To try it before using your own data, run it on the made-up statement in [examples/sample-statement.csv](examples/sample-statement.csv).

## Getting a file from your bank

Most banks and card providers offer this in online banking, usually under **Statements**, **Activity** or **Download transactions**. Choose **CSV** (sometimes called "spreadsheet" or "Excel CSV"). Export at least 3 months, and ideally 12, so yearly charges show up too.

`subspot` works out the date, description and amount columns on its own. It also handles:

- separate "money in" and "money out" columns
- spending shown as negative numbers (bank accounts) or positive numbers (most credit cards)
- US (`01/31/2026`), European (`31.01.2026`) and ISO (`2026-01-31`) dates
- `1,234.56` and `1.234,56` amounts, and `;` or tab separators
- account details printed above the header row

You can pass several files at once, for example a checking account and a credit card: `subspot checking.csv card.csv`.

### OFX and QFX files

If your bank offers **OFX** or **QFX** (often called "Quicken" or "Money"), that works too: `subspot checking.ofx`. These files already say which field is which, so the column and date options don't apply. You can mix them with CSV files in one run, but don't pass the same period for the same account twice, or its charges are counted twice.

## Options

| Option | What it does |
| --- | --- |
| `--ignore TEXT` | Skip charges whose description contains `TEXT` (repeatable), e.g. `--ignore rent` |
| `--min-amount N` | Ignore charges under `N` |
| `--since DATE` | Only use transactions on or after `DATE`, e.g. `--since 2026-01-01` |
| `--include-income` | Also list recurring money in, like paychecks, in its own section |
| `--rename FILE` | Name merchants yourself (see below) |
| `--ics FILE` | Also write expected renewals to a calendar file (see below) |
| `--html FILE` | Also write the results as a single page you can open in a browser |
| `--compare FILE` | Show what changed since an earlier run saved with `--format json` (see below) |
| `--currency SYMBOL` | Symbol shown before amounts (default `$`) |
| `--format json` / `csv` | Machine-readable output |
| `--dayfirst` | Read ambiguous dates like `03/04/2026` as 3 April |
| `--date-col`, `--desc-col`, `--amount-col` | Name the columns yourself if detection fails |
| `--debit-col`, `--credit-col` | For exports with separate money out and money in columns |
| `--charges-positive` / `--charges-negative` | Say how spending is signed, if the guess is wrong |

## Naming merchants yourself

If a merchant shows up under an odd name, or one service is split across two descriptions, write a small text file with one rule per line:

```
# description text -> name to show
AMZN PRIME -> Prime membership
NETFLIX -> Netflix
```

Then pass it with `subspot transactions.csv --rename renames.txt`. A rule applies when its text appears anywhere in a description, ignoring case, and the first matching rule wins. Charges with the same new name are grouped together.

## Renewal reminders

`subspot transactions.csv --ics renewals.ics` also writes a calendar file with an event on the date each active charge is next expected, repeating on its schedule. Import it into Apple Calendar, Google Calendar or Outlook. Each event has a reminder 1 day before, or 2 weeks before for yearly charges and 1 week before for 3- and 6-monthly ones, so a yearly renewal doesn't catch you by surprise. Running it again on a newer statement and re-importing updates the same events instead of adding copies.

## HTML report

`subspot transactions.csv --html report.html` also writes the results as one self-contained HTML file: totals per year and per month, the active charges with price increases highlighted, possibly cancelled ones, and recurring income when you pass `--include-income`. It has no scripts and loads nothing from the internet, so it's safe to keep next to your statements or print.

## What changed since last time

Save a run as JSON, and compare a newer statement against it later:

```bash
subspot june.csv --format json > june.json
subspot december.csv --compare june.json
```

```
Since june.json:
  new      Cloudbox Storage, $2.99 every month
  gone     Gamehub Plus
  price    Streamflix, $15.49 -> $17.99
```

"New" charges are active now but weren't in the earlier run, "gone" ones were active then and aren't now, and "price" lists charges whose amount changed. Names are matched ignoring case, so use the same `--rename` file for both runs. With `--format json` or `csv`, the comparison goes to stderr so the output stays machine-readable.

## How it decides something is recurring

1. Descriptions are cleaned up, so `SQ *CORNER BAKERY #0412 SEATTLE WA` and `SQ *CORNER BAKERY #0398` count as the same merchant.
2. Charges at one merchant are split by amount, so two different plans at the same store are tracked separately.
3. A group counts as recurring when at least 75% of the gaps between charges match a schedule: weekly, every 2 weeks, twice a month (`half month`), monthly, every 3 or 6 months, or yearly. Monthly charges need 3 or more payments, and yearly charges need 2.
4. A charge that hasn't appeared for more than 1.5 cycles is listed as **possibly cancelled**.

With `--include-income`, money coming in goes through the same steps and is listed under **Recurring income**, with its own yearly total. In JSON and CSV output, each row then gets a `kind` of `charge` or `income`. One-off refunds don't show up, because they don't repeat.

Groceries and restaurants rarely show up, because their amounts vary too much. Rent, loans and utilities with fixed bills do show up, because they are recurring charges too. Use `--ignore` to hide them.

## Privacy

- `subspot` makes no network connections, needs no account, and has no dependencies beyond Python itself.
- It only reads the files you pass and prints to your terminal.
- Don't commit real statements to git. This repo's `.gitignore` blocks CSV files outside `examples/`, and all OFX and QFX files.

## Disclaimer

`subspot` gives estimates based on patterns in your data. It can miss charges or flag something that isn't a subscription. Always check with the merchant or your bank before cancelling anything. This is not financial advice.

## Contributing

Bug reports with a small, anonymized example row are the most helpful. Replace real names and amounts. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](ROADMAP.md).

## License

[MIT](LICENSE)
