import numpy as np

from kestrel.research.fetch import fetch_hourly
from kestrel.research.regime import BEAR, BULL, SIDEWAYS, regime_labels

H = 3600 * 1000


class FakeExchange:
    """Serves 1000-bar pages from a fixed history, like a paginating exchange."""
    def __init__(self, n_hours):
        self.rows = [[i * H, 1.0, 1.0, 1.0, 1.0, 1.0] for i in range(n_hours)]
        self.calls = 0

    def fetch_ohlcv(self, symbol, timeframe, since=None, limit=None):
        self.calls += 1
        return [r for r in self.rows if r[0] >= since][:limit]


def test_pagination_collects_every_hour_exactly_once_and_stops_at_until():
    ex = FakeExchange(2500)
    rows = fetch_hourly(ex, "BTC/USD", since_ms=0, until_ms=2400 * H)
    assert [r[0] for r in rows] == [i * H for i in range(2400)]
    assert ex.calls >= 3


def test_pagination_ends_when_the_exchange_has_no_more_data():
    ex = FakeExchange(1500)
    rows = fetch_hourly(ex, "BTC/USD", since_ms=0, until_ms=10_000 * H)
    assert len(rows) == 1500


def test_regime_uses_trailing_90_day_return_with_20_percent_bands():
    n = 540 + 3
    close = np.full(n, 100.0)
    close[540] = 125.0   # +25% over 540 bars
    close[541] = 79.0    # -21%
    close[542] = 110.0   # +10%
    lab = regime_labels(close)
    assert lab[540] == BULL and lab[541] == BEAR and lab[542] == SIDEWAYS
    assert lab[0] == SIDEWAYS  # not enough history: treated as sideways
