"""Persistent bot state.

Written atomically so a crash mid-write cannot corrupt it, and a corrupt file
recovers to a flat state rather than stopping the bot from ever starting.
"""
from __future__ import annotations
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path

from kestrel.signals import Position

log = logging.getLogger(__name__)


@dataclass
class BotState:
    positions: dict[str, Position]
    last_action: dict[str, str]
    last_action_ts: dict[str, int]
    last_report_slot: str | None
    last_fetch_ok_ts: int | None
    last_blind_alert_ts: int | None

    @classmethod
    def empty(cls) -> "BotState":
        return cls({}, {}, {}, None, None, None)


def load_state(path: Path) -> BotState:
    if not path.exists():
        return BotState.empty()
    try:
        raw = json.loads(path.read_text())
        positions = {
            symbol: Position(p["state"], p["entry_price"], p["stop_price"])
            for symbol, p in raw.get("positions", {}).items()
        }
        return BotState(
            positions=positions,
            last_action=raw.get("last_action", {}),
            last_action_ts=raw.get("last_action_ts", {}),
            last_report_slot=raw.get("last_report_slot"),
            last_fetch_ok_ts=raw.get("last_fetch_ok_ts"),
            last_blind_alert_ts=raw.get("last_blind_alert_ts"),
        )
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError, UnicodeDecodeError, OSError) as exc:
        log.error(
            "state file at %s is unreadable (%s). Starting FLAT on every symbol. "
            "The ledger is untouched.", path, exc,
        )
        return BotState.empty()


def save_state(path: Path, state: BotState) -> None:
    payload = {
        "positions": {
            symbol: {
                "state": p.state,
                "entry_price": p.entry_price,
                "stop_price": p.stop_price,
            }
            for symbol, p in state.positions.items()
        },
        "last_action": state.last_action,
        "last_action_ts": state.last_action_ts,
        "last_report_slot": state.last_report_slot,
        "last_fetch_ok_ts": state.last_fetch_ok_ts,
        "last_blind_alert_ts": state.last_blind_alert_ts,
    }
    _atomic_write(path, json.dumps(payload, indent=2))


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)
