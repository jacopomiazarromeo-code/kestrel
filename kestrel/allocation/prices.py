"""Monthly dividend-adjusted series, fetched once and cached on disk.

The fetcher is injected so tests never touch the network, and the cache exists
so a result can be reproduced later without depending on a vendor still being
reachable, or still returning the same numbers.
"""
from __future__ import annotations
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

YAHOO = ("https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
         "?period1=0&period2=2000000000&interval=1mo&events=div%2Csplit")


def fetch_yahoo_monthly(symbol: str) -> dict[str, float]:
    """Month -> adjusted close. Adjusted, so dividends are reinvested."""
    request = urllib.request.Request(
        YAHOO.format(symbol=symbol), headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)["chart"]["result"][0]

    stamps = payload["timestamp"]
    adjusted = payload["indicators"]["adjclose"][0]["adjclose"]
    series: dict[str, float] = {}
    for stamp, value in zip(stamps, adjusted):
        if value is None:
            continue
        month = datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m")
        series[month] = float(value)
    return series


class PriceStore:
    def __init__(self, cache_dir: Path, fetcher=fetch_yahoo_monthly) -> None:
        self.cache_dir = Path(cache_dir)
        self._fetcher = fetcher

    def monthly_adjusted(self, symbol: str) -> dict[str, float]:
        path = self.cache_dir / f"{symbol}.json"
        if path.exists():
            return json.loads(path.read_text())

        series = self._fetcher(symbol)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(series, indent=0, sort_keys=True))
        return series


def align(
    series_by_symbol: dict[str, dict[str, float]], order: tuple[str, ...]
) -> tuple[list[str], list[tuple[float, ...]]]:
    """Common months, and the per-month returns for each symbol in `order`.

    Returns are formed only between consecutive shared months, so a symbol that
    starts late truncates the sample rather than silently contributing a gap.
    """
    shared = sorted(set.intersection(*(set(s) for s in series_by_symbol.values())))

    months: list[str] = []
    rows: list[tuple[float, ...]] = []
    for previous, current in zip(shared, shared[1:]):
        months.append(current)
        rows.append(tuple(
            series_by_symbol[symbol][current] / series_by_symbol[symbol][previous] - 1.0
            for symbol in order
        ))
    return months, rows
