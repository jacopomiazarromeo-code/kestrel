"""Public market data via ccxt. No API key, no account, no trade permission.

The exchange object is injected so tests never import ccxt and never touch the
network.
"""
from __future__ import annotations
import logging
import time

from kestrel.config import MarketCfg, StrategyCfg
from kestrel.signals import Candle

log = logging.getLogger(__name__)

BACKOFF_SECONDS = (2, 8, 30)
LIVE_TIMEFRAME = "1m"     # what last_price() polls for the live stop check


def required_timeframes(cfg: StrategyCfg) -> list[str]:
    """Every timeframe the bot will ask an exchange for while it runs.

    The live stop check polls LIVE_TIMEFRAME on every single tick, so an
    exchange that cannot serve it breaks the risk control rather than merely a
    chart. Leaving it out of the startup validation meant that failure arrived
    hours later, in the one moment the stop was needed.
    """
    return [cfg.entry_timeframe, cfg.regime_timeframe, LIVE_TIMEFRAME]


class MarketError(Exception):
    """Market data could not be fetched from any configured exchange."""


def _default_factory(exchange_id: str):
    import ccxt  # imported lazily so tests and the CLI stay fast

    return getattr(ccxt, exchange_id)({"enableRateLimit": True})


class MarketFeed:
    def __init__(self, cfg: MarketCfg, exchange_factory=None) -> None:
        self.cfg = cfg
        self._factory = exchange_factory or _default_factory
        self._cache: dict[str, object] = {}

    def _exchange(self, exchange_id: str):
        if exchange_id not in self._cache:
            self._cache[exchange_id] = self._factory(exchange_id)
        return self._cache[exchange_id]

    def _raw(self, symbol: str, timeframe: str, limit: int) -> list[list]:
        errors: list[str] = []
        for exchange_id in (self.cfg.exchange, self.cfg.fallback_exchange):
            for attempt, pause in enumerate((0, *BACKOFF_SECONDS)):
                if pause:
                    time.sleep(pause)
                try:
                    rows = self._exchange(exchange_id).fetch_ohlcv(
                        symbol, timeframe, limit=limit
                    )
                    if rows:
                        if exchange_id != self.cfg.exchange:
                            log.warning("using fallback exchange %s", exchange_id)
                        return rows
                    errors.append(f"{exchange_id}: empty response")
                except Exception as exc:  # ccxt raises a wide family of errors
                    errors.append(f"{exchange_id} attempt {attempt + 1}: {exc}")
        raise MarketError(
            f"could not fetch {symbol} {timeframe} from any exchange. " + "; ".join(errors)
        )

    def fetch(self, symbol: str, timeframe: str, limit: int) -> list[Candle]:
        """Closed candles only. The newest row is still forming, so it is dropped."""
        rows = self._raw(symbol, timeframe, limit)
        closed = rows[:-1]
        if not closed:
            raise MarketError(f"{symbol} {timeframe} returned no closed candles")
        return [
            Candle(ts=int(r[0]), open=float(r[1]), high=float(r[2]),
                   low=float(r[3]), close=float(r[4]), volume=float(r[5]))
            for r in closed
        ]

    def last_price(self, symbol: str) -> float:
        """The newest close, forming candle included. Used for live stop checks."""
        rows = self._raw(symbol, LIVE_TIMEFRAME, 2)
        return float(rows[-1][4])


def check_timeframes(cfg: MarketCfg, timeframes: list[str], exchange_factory=None) -> None:
    """Refuse to start if either exchange cannot serve a timeframe the strategy needs.

    ccxt exposes `timeframes` as a static attribute, so this costs no network call.
    Coinbase, the original fallback choice, has no 4h granularity: it could serve the
    entry engine but never the regime filter. A fallback that silently cannot answer
    half the strategy is worse than none, because it fails only when finally needed.
    """
    factory = exchange_factory or _default_factory
    for exchange_id in (cfg.exchange, cfg.fallback_exchange):
        supported = set(getattr(factory(exchange_id), "timeframes", None) or {})
        missing = [t for t in timeframes if t not in supported]
        if missing:
            raise MarketError(
                f"exchange {exchange_id!r} does not support timeframe(s) "
                f"{', '.join(missing)}. It supports: {', '.join(sorted(supported))}. "
                f"Pick a different exchange in config.toml."
            )
