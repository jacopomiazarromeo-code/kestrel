"""Report scheduling in the configured wall-clock zone.

Times are compared as wall-clock hours in the configured zone, never as a fixed
offset from UTC, so both daylight-saving transitions are handled without special
cases. The zone comes from config, never from the machine: this bot has already
crossed an ocean once.
"""
from __future__ import annotations
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from kestrel.config import ScheduleCfg

LOOKBACK_DAYS = 4


def local_now(cfg: ScheduleCfg) -> datetime:
    return datetime.now(tz=ZoneInfo(cfg.timezone))


def slot_key(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H")


def is_silent(slot: str, cfg: ScheduleCfg) -> bool:
    return int(slot[-2:]) in cfg.silent_hours


def due_slot(
    now: datetime, cfg: ScheduleCfg, last_slot: str | None
) -> tuple[str, bool] | None:
    """The most recent report slot at or before `now` that has not been sent yet.

    Returns (slot_key, is_late) or None. When several slots were missed because
    the machine was asleep, only the newest is returned: four stale reports at
    once is noise, one report plus a note is information.
    """
    if now.tzinfo is None:
        raise ValueError("due_slot requires a timezone-aware datetime")

    zone = ZoneInfo(cfg.timezone)
    now = now.astimezone(zone)

    candidates: list[datetime] = []
    for day_offset in range(LOOKBACK_DAYS):
        day = (now - timedelta(days=day_offset)).date()
        for hour in cfg.report_hours:
            moment = datetime(day.year, day.month, day.day, hour, tzinfo=zone)
            if moment <= now:
                candidates.append(moment)
    if not candidates:
        return None

    newest = max(candidates)
    key = slot_key(newest)
    if last_slot is not None and key <= last_slot:
        return None

    is_late = (now - newest) > timedelta(minutes=cfg.tick_minutes)
    return key, is_late
