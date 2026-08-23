"""The paper ledger: an append-only record of every signal, and the arithmetic
that turns closed round-trips into a hypothetical return.

Hypothetical is the operative word. No fees, no slippage, closing prices only.
Real results would be worse, and every message that quotes these numbers says so.
"""
from __future__ import annotations
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Summary:
    total_pct: float
    trades: int
    wins: int
    losses: int
    open_symbols: list[str]


def append_entry(path: Path, entry: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as handle:
        handle.write(json.dumps(entry) + "\n")
        handle.flush()
        # state.json is fsynced before its rename, so without the same here a
        # power loss could leave the state saying LONG with no ledger row to
        # match it, and an unmatched position is a trade that never appears in
        # the P&L at all.
        os.fsync(handle.fileno())


def read_entries(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows: list[dict] = []
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
            else:
                log.warning("ledger line %d is not a JSON object, skipping it", number)
        except json.JSONDecodeError:
            log.warning("ledger line %d is not valid JSON, skipping it", number)
    return rows


def summarise(entries: list[dict]) -> Summary:
    open_entry: dict[str, float] = {}
    returns: list[float] = []

    for row in entries:
        action = row.get("action")
        symbol = row.get("symbol")
        price = row.get("price")
        if action == "BUY":
            open_entry[symbol] = price
        elif action == "SELL" and symbol in open_entry:
            bought = open_entry.pop(symbol)
            if bought:
                returns.append((price - bought) / bought * 100.0)

    return Summary(
        total_pct=round(sum(returns), 2),
        trades=len(returns),
        wins=sum(1 for r in returns if r > 0),
        losses=sum(1 for r in returns if r <= 0),
        open_symbols=sorted(open_entry),
    )
