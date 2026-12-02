"""Paginated hourly OHLCV download from a public exchange endpoint (no keys)."""
from __future__ import annotations

HOUR_MS = 3600 * 1000


def fetch_hourly(exchange, symbol: str, since_ms: int, until_ms: int, page: int = 1000) -> list[list[float]]:
    rows: dict[int, list[float]] = {}
    cursor = since_ms
    while cursor < until_ms:
        batch = exchange.fetch_ohlcv(symbol, "1h", since=cursor, limit=page)
        batch = [r for r in batch if r[0] >= cursor]
        if not batch:
            break
        for r in batch:
            if r[0] < until_ms:
                rows[int(r[0])] = list(r)
        next_cursor = int(batch[-1][0]) + HOUR_MS
        if next_cursor <= cursor:
            break
        cursor = next_cursor
    return [rows[t] for t in sorted(rows)]
