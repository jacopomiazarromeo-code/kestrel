import pytest
from kestrel.config import MarketCfg
from kestrel.market import MarketFeed, MarketError

CFG = MarketCfg(exchange="kraken", fallback_exchange="bitstamp", symbols=["BTC/USD"])

def ohlcv(n, base=100.0):
    # ccxt shape: [timestamp_ms, open, high, low, close, volume]
    return [[i * 3_600_000, base + i, base + i + 1, base + i - 1, base + i, 5.0]
            for i in range(n)]

class FakeExchange:
    def __init__(self, rows=None, fail_times=0):
        self.rows = rows if rows is not None else ohlcv(10)
        self.fail_times = fail_times
        self.calls = 0
    def fetch_ohlcv(self, symbol, timeframe, limit=None):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError("network is down")
        return self.rows

def factory_for(mapping):
    return lambda exchange_id: mapping[exchange_id]

def test_fetch_returns_candles(monkeypatch):
    feed = MarketFeed(CFG, exchange_factory=factory_for({"kraken": FakeExchange()}))
    monkeypatch.setattr("kestrel.market.time.sleep", lambda s: None)
    candles = feed.fetch("BTC/USD", "1h", 10)
    assert candles[0].close == 100.0
    assert candles[0].ts == 0

def test_the_still_forming_last_candle_is_dropped(monkeypatch):
    feed = MarketFeed(CFG, exchange_factory=factory_for({"kraken": FakeExchange(ohlcv(10))}))
    monkeypatch.setattr("kestrel.market.time.sleep", lambda s: None)
    assert len(feed.fetch("BTC/USD", "1h", 10)) == 9

def test_retries_then_succeeds(monkeypatch):
    ex = FakeExchange(fail_times=2)
    feed = MarketFeed(CFG, exchange_factory=factory_for({"kraken": ex}))
    monkeypatch.setattr("kestrel.market.time.sleep", lambda s: None)
    assert len(feed.fetch("BTC/USD", "1h", 10)) == 9
    assert ex.calls == 3

def test_falls_back_to_the_second_exchange(monkeypatch):
    primary = FakeExchange(fail_times=99)
    backup = FakeExchange(ohlcv(6, base=500.0))
    feed = MarketFeed(CFG, exchange_factory=factory_for(
        {"kraken": primary, "bitstamp": backup}))
    monkeypatch.setattr("kestrel.market.time.sleep", lambda s: None)
    candles = feed.fetch("BTC/USD", "1h", 10)
    assert candles[0].close == 500.0

def test_raises_when_both_exchanges_fail(monkeypatch):
    feed = MarketFeed(CFG, exchange_factory=factory_for(
        {"kraken": FakeExchange(fail_times=99), "bitstamp": FakeExchange(fail_times=99)}))
    monkeypatch.setattr("kestrel.market.time.sleep", lambda s: None)
    with pytest.raises(MarketError):
        feed.fetch("BTC/USD", "1h", 10)

def test_empty_response_is_an_error(monkeypatch):
    feed = MarketFeed(CFG, exchange_factory=factory_for(
        {"kraken": FakeExchange(rows=[]), "bitstamp": FakeExchange(rows=[])}))
    monkeypatch.setattr("kestrel.market.time.sleep", lambda s: None)
    with pytest.raises(MarketError):
        feed.fetch("BTC/USD", "1h", 10)

def test_timeframe_support_is_checked_up_front():
    """Coinbase has no 4h granularity. A fallback that cannot answer the regime
    filter must be rejected at startup, not discovered during an outage."""
    from kestrel.market import check_timeframes, MarketError

    class TF:
        def __init__(self, tfs): self.timeframes = {t: t for t in tfs}

    ok = lambda eid: TF(["1m", "1h", "4h", "1d"])
    check_timeframes(CFG, ["1h", "4h"], exchange_factory=ok)   # must not raise

    def bad(eid):
        return TF(["1m", "1h", "4h"]) if eid == "kraken" else TF(["1h", "2h", "6h"])
    with pytest.raises(MarketError, match="4h"):
        check_timeframes(CFG, ["1h", "4h"], exchange_factory=bad)

def test_last_price_is_the_newest_close_including_the_forming_candle(monkeypatch):
    rows = ohlcv(5)
    feed = MarketFeed(CFG, exchange_factory=factory_for({"kraken": FakeExchange(rows)}))
    monkeypatch.setattr("kestrel.market.time.sleep", lambda s: None)
    assert feed.last_price("BTC/USD") == rows[-1][4]

def test_the_live_stop_timeframe_is_one_of_the_required_ones():
    """last_price polls it on every tick for the stop check, so an exchange
    that cannot serve it breaks the risk control, not merely a chart."""
    from kestrel.config import StrategyCfg
    from kestrel.market import LIVE_TIMEFRAME, required_timeframes

    cfg = StrategyCfg("4h", 50, 200, "1h", 20, 50, 14, 75.0, 14, 1.5, 0.25)
    assert required_timeframes(cfg) == ["1h", "4h", LIVE_TIMEFRAME]

def test_last_price_asks_for_the_timeframe_that_is_validated(monkeypatch):
    """The constant is what ties the poll and the startup check together, so
    the two cannot drift apart."""
    from kestrel.market import LIVE_TIMEFRAME

    asked = []

    class Recorder(FakeExchange):
        def fetch_ohlcv(self, symbol, timeframe, limit=None):
            asked.append(timeframe)
            return super().fetch_ohlcv(symbol, timeframe, limit)

    feed = MarketFeed(CFG, exchange_factory=factory_for({"kraken": Recorder()}))
    monkeypatch.setattr("kestrel.market.time.sleep", lambda s: None)
    feed.last_price("BTC/USD")
    assert asked == [LIVE_TIMEFRAME]
