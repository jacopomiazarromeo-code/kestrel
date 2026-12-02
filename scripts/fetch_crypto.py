"""Freeze the study's price data: hourly Bitstamp OHLCV, 2018-01-01 to 2026-11-30 inclusive.

Public endpoint, no keys. Writes data/crypto/<PAIR>_1h.json and
data/crypto/MANIFEST.sha256. Run once; the files, not a re-download, are the
data (vendors revise history).
"""
from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kestrel.research.data import sha256_file          # noqa: E402
from kestrel.research.fetch import fetch_hourly        # noqa: E402

SYMBOLS = {"BTC/USD": "BTCUSD", "ETH/USD": "ETHUSD"}
SINCE = int(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
UNTIL = int(dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)  # exclusive


def main() -> None:
    import ccxt

    out = ROOT / "data" / "crypto"
    out.mkdir(parents=True, exist_ok=True)
    exchange = ccxt.bitstamp({"enableRateLimit": True})
    lines = []
    for symbol, tag in SYMBOLS.items():
        rows = fetch_hourly(exchange, symbol, SINCE, UNTIL)
        path = out / f"{tag}_1h.json"
        path.write_text(json.dumps(rows))
        lines.append(f"{sha256_file(path)}  {path.name}")
        zero = sum(1 for r in rows if r[5] == 0)
        print(f"{symbol}: {len(rows)} hourly bars, {zero} zero-volume, "
              f"{dt.datetime.fromtimestamp(rows[0][0] / 1000, dt.UTC):%Y-%m-%d} to "
              f"{dt.datetime.fromtimestamp(rows[-1][0] / 1000, dt.UTC):%Y-%m-%d %H:%M}")
    (out / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")
    print("manifest written; commit MANIFEST.sha256 (raw files are gitignored)")


if __name__ == "__main__":
    main()
