"""Compare results with an earlier run saved with --format json."""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .detect import Subscription
from .load import LoadError


@dataclass(frozen=True)
class Changes:
    new: list[Subscription]
    gone: list[str]
    repriced: list[tuple[Subscription, Decimal]]

    def __bool__(self) -> bool:
        return bool(self.new or self.gone or self.repriced)


def read_previous(path: str | Path) -> dict[str, tuple[str, Decimal]]:
    """Return the active charges in a saved run, keyed by lowercase name, as (name, amount)."""
    path = Path(path)
    hint = f"{path}: expected a file saved with 'subspot --format json'"
    try:
        rows = json.loads(path.read_bytes().decode("utf-8-sig"))
    except FileNotFoundError:
        raise LoadError(f"{path}: file not found") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise LoadError(hint) from None
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise LoadError(hint)
    previous = {}
    for row in rows:
        if row.get("kind", "charge") != "charge" or not row.get("active"):
            continue
        try:
            name = str(row["name"])
            previous[name.lower()] = (name, Decimal(str(row["amount"])))
        except (KeyError, InvalidOperation):
            raise LoadError(hint) from None
    return previous


def compare(subs: list[Subscription], previous: dict[str, tuple[str, Decimal]]) -> Changes:
    active = {s.name.lower(): s for s in subs if s.active}
    new = [s for key, s in active.items() if key not in previous]
    gone = [name for key, (name, _) in previous.items() if key not in active]
    repriced = [
        (s, previous[key][1]) for key, s in active.items() if key in previous and s.amount != previous[key][1]
    ]
    return Changes(new, gone, repriced)
