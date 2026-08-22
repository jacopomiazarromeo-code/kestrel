import pytest
from kestrel.indicators import ema, rsi, atr

def test_ema_warmup_is_none_then_sma_seed():
    vals = [1, 2, 3, 4, 5, 6]
    out = ema(vals, 3)
    assert len(out) == len(vals)
    assert out[:2] == [None, None]
    assert out[2] == pytest.approx(2.0)          # SMA of 1,2,3
    assert out[3] == pytest.approx(3.0)          # 4*0.5 + 2*0.5
    assert out[4] == pytest.approx(4.0)
    assert out[5] == pytest.approx(5.0)

def test_ema_period_one_is_the_input():
    assert ema([3.0, 7.0, 11.0], 1) == pytest.approx([3.0, 7.0, 11.0])

def test_ema_rejects_short_input():
    with pytest.raises(ValueError):
        ema([1.0, 2.0], 5)

def test_rsi_all_gains_is_100():
    out = rsi([float(i) for i in range(1, 20)], 14)
    assert out[-1] == pytest.approx(100.0)

def test_rsi_all_losses_is_zero():
    out = rsi([float(i) for i in range(20, 1, -1)], 14)
    assert out[-1] == pytest.approx(0.0)

def test_rsi_length_and_warmup():
    closes = [float(i) for i in range(1, 21)]
    out = rsi(closes, 14)
    assert len(out) == len(closes)
    assert out[13] is None
    assert out[14] is not None

def test_atr_constant_range_equals_that_range():
    n = 30
    highs = [11.0] * n
    lows = [9.0] * n
    closes = [10.0] * n
    out = atr(highs, lows, closes, 14)
    assert len(out) == n
    assert out[13] is None
    assert out[14] == pytest.approx(2.0)
    assert out[-1] == pytest.approx(2.0)

def test_atr_uses_true_range_across_gaps():
    # a gap up: high-low is 1, but the gap from the previous close is 5
    highs = [10.0, 16.0] + [16.0] * 20
    lows = [9.0, 15.0] + [15.0] * 20
    closes = [10.0, 15.5] + [15.5] * 20
    out = atr(highs, lows, closes, 2)
    assert out[2] is not None
    assert out[2] > 1.0

def test_all_three_reject_a_period_below_one():
    """All three indicator functions must reject period < 1 with a clean ValueError."""
    with pytest.raises(ValueError, match="period must be at least 1"):
        ema([1.0, 2.0, 3.0], 0)
    with pytest.raises(ValueError, match="period must be at least 1"):
        rsi([1.0, 2.0, 3.0], 0)
    with pytest.raises(ValueError, match="period must be at least 1"):
        atr([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], [1.0, 2.0, 3.0], 0)

def test_atr_rejects_mismatched_input_lengths():
    """ATR must reject when highs, lows and closes have different lengths."""
    with pytest.raises(ValueError, match="highs, lows and closes must be the same length"):
        atr([1.0, 2.0], [1.0, 2.0, 3.0], [1.0, 2.0, 3.0], 1)
