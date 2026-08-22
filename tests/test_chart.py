import pytest
from pathlib import Path
from kestrel.chart import Panel, render_report
from kestrel.signals import Candle

def candles(n=180, base=100.0):
    return [Candle(ts=i * 3_600_000, open=base + i, high=base + i + 2,
                   low=base + i - 2, close=base + i + 1, volume=3.0)
            for i in range(n)]

def panel(symbol="BTC/USD", regime="BULL", stop=95.0):
    return Panel(symbol=symbol, candles=candles(), regime=regime, action="LONG",
                 price=277.0, change_pct=2.14, stop=stop, markers=[(120, "BUY")])

def test_writes_a_png(tmp_path):
    out = render_report([panel(), panel("ETH/USD", "NEUTRAL", None)],
                        tmp_path / "r.png", fast=20, slow=50)
    assert out.exists()
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

def test_handles_a_single_panel(tmp_path):
    out = render_report([panel()], tmp_path / "one.png", fast=20, slow=50)
    assert out.exists()

def test_handles_a_panel_with_no_stop_and_no_markers(tmp_path):
    p = Panel(symbol="ETH/USD", candles=candles(), regime="NEUTRAL", action="STAY OUT",
              price=1.0, change_pct=-0.4, stop=None, markers=[])
    out = render_report([p], tmp_path / "flat.png", fast=20, slow=50)
    assert out.exists()

def test_rejects_an_empty_panel_list(tmp_path):
    with pytest.raises(ValueError):
        render_report([], tmp_path / "none.png", fast=20, slow=50)

def test_short_history_does_not_crash(tmp_path):
    p = Panel(symbol="BTC/USD", candles=candles(n=8), regime="NEUTRAL", action="STAY OUT",
              price=1.0, change_pct=0.0, stop=None, markers=[])
    out = render_report([p], tmp_path / "short.png", fast=20, slow=50)
    assert out.exists()
