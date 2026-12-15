# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [0.8.0] - 2026-12-15

### Added
- OFX and QFX (Quicken) statements work the same way as CSV files, and you can mix them in one run

## [0.7.0] - 2026-12-08

### Added
- `--compare FILE` to show new, gone and repriced charges since an earlier run saved with `--format json`

## [0.6.0] - 2026-12-04

### Added
- `--html FILE` to also write the results as a single HTML page with totals, active and possibly cancelled charges, highlighted price increases and, with `--include-income`, recurring income. It works offline and contains no scripts.

## [0.5.0] - 2026-11-25

### Added
- `--ics FILE` to write expected renewals to a calendar file you can import or subscribe to, with a reminder before each one

## [0.4.0] - 2026-11-21

### Added
- `--rename FILE` to name merchants yourself, with lines like `AMZN PRIME -> Prime membership`

## [0.3.0] - 2026-11-17

### Added
- `--include-income` to list recurring money in, like paychecks, in its own section
- Twice-a-month schedule (`half month`), so pay on the 1st and 15th isn't counted as every 2 weeks

## [0.2.0] - 2026-11-09

### Added
- `--since DATE` to only use transactions on or after a date

## [0.1.0] - 2026-10-29

### Added
- Detect weekly, every 2 weeks, monthly, 3-monthly, 6-monthly and yearly charges
- Automatic detection of CSV columns, date formats, number formats and separators
- Price change and possibly-cancelled flags
- Table, JSON and CSV output
- Made-up sample statement for trying it safely
