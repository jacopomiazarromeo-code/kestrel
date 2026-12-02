"""Kestrel's shipped rule replayed as a 0/1 hourly position series (baseline 3).

Same decide() the bot runs, same config, no re-tuning. Two approximations, both
stated in the paper: the indicator windows are bounded (last 1000 hourly and 300
4h candles) so the replay is linear rather than quadratic, which changes EMA
seeding slightly versus a full-history replay; and the position at hour i is
filled at hour i's close.
"""
from __future__ import annotations
from bisect import bisect_right

import numpy as np

from kestrel.config import StrategyCfg
from kestrel.signals import LONG, Candle, Position, decide

WARMUP = 60
WINDOW_1H = 1000
WINDOW_4H = 300


def kestrel_positions(candles_1h: list[Candle], candles_4h: list[Candle], cfg: StrategyCfg) -> np.ndarray:
    n = len(candles_1h)
    pos = np.zeros(n, dtype=int)
    if len(candles_4h) < 2:
        return pos
    interval = candles_4h[1].ts - candles_4h[0].ts
    close_times = [c.ts + interval for c in candles_4h]
    state = Position.flat()
    for i in range(WARMUP, n):
        w1 = candles_1h[max(0, i + 1 - WINDOW_1H): i + 1]
        k = bisect_right(close_times, candles_1h[i].ts)   # 4h candles closed by now
        w4 = candles_4h[max(0, k - WINDOW_4H): k] or candles_4h[:1]
        state = decide(w1, w4, state, cfg).position
        pos[i] = 1 if state.state == LONG else 0
    return pos
