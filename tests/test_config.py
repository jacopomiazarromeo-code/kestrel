import pytest
from pathlib import Path
from kestrel.config import load_config, ConfigError

def write(root: Path, toml_text: str, env_text: str = "TELEGRAM_BOT_TOKEN=t\nTELEGRAM_CHAT_ID=1\n"):
    (root / "config.toml").write_text(toml_text)
    (root / ".env").write_text(env_text)

GOOD = """
[market]
exchange = "kraken"
fallback_exchange = "bitstamp"
symbols = ["BTC/USD"]
[schedule]
timezone = "America/New_York"
report_hours = [8, 14, 20, 2]
silent_hours = [2]
tick_minutes = 15
[strategy]
regime_timeframe = "4h"
regime_fast = 50
regime_slow = 200
entry_timeframe = "1h"
entry_fast = 20
entry_slow = 50
rsi_period = 14
rsi_max_entry = 75.0
atr_period = 14
atr_stop_mult = 1.5
min_atr_pct = 0.25
[alerts]
change_cooldown_minutes = 60
blind_alert_after_hours = 2
port = 8765
"""

def test_loads_good_config(tmp_path):
    write(tmp_path, GOOD)
    cfg = load_config(tmp_path)
    assert cfg.market.symbols == ["BTC/USD"]
    assert cfg.schedule.timezone == "America/New_York"
    assert cfg.strategy.atr_stop_mult == 1.5
    assert cfg.telegram_token == "t"
    assert cfg.telegram_chat_id == "1"

def test_missing_env_fails_loud(tmp_path):
    write(tmp_path, GOOD, env_text="TELEGRAM_BOT_TOKEN=\nTELEGRAM_CHAT_ID=\n")
    with pytest.raises(ConfigError, match="TELEGRAM_BOT_TOKEN"):
        load_config(tmp_path)

def test_unknown_timezone_fails_loud(tmp_path):
    write(tmp_path, GOOD.replace("America/New_York", "Mars/Olympus"))
    with pytest.raises(ConfigError, match="timezone"):
        load_config(tmp_path)

def test_fast_period_must_be_below_slow(tmp_path):
    write(tmp_path, GOOD.replace("regime_fast = 50", "regime_fast = 500"))
    with pytest.raises(ConfigError, match="regime_fast"):
        load_config(tmp_path)

def test_missing_required_strategy_key_fails_loud(tmp_path):
    bad_toml = GOOD.replace("rsi_max_entry = 75.0\n", "")
    write(tmp_path, bad_toml)
    with pytest.raises(ConfigError, match="strategy"):
        load_config(tmp_path)

def test_extra_key_in_section_fails_loud(tmp_path):
    bad_toml = GOOD.replace("[market]\n", "[market]\nextra_field = \"unexpected\"\n")
    write(tmp_path, bad_toml)
    with pytest.raises(ConfigError, match="market"):
        load_config(tmp_path)

def test_entry_fast_must_be_below_slow(tmp_path):
    write(tmp_path, GOOD.replace("entry_fast = 20", "entry_fast = 500"))
    with pytest.raises(ConfigError, match="entry_fast"):
        load_config(tmp_path)

def test_tick_minutes_of_zero_is_refused(tmp_path):
    """run_forever sleeps tick_minutes * 60 between ticks, so zero turns it
    into a hot loop hammering the exchange."""
    write(tmp_path, GOOD.replace("tick_minutes = 15", "tick_minutes = 0"))
    with pytest.raises(ConfigError, match="tick_minutes"):
        load_config(tmp_path)

def test_a_negative_tick_is_refused_too(tmp_path):
    write(tmp_path, GOOD.replace("tick_minutes = 15", "tick_minutes = -5"))
    with pytest.raises(ConfigError, match="tick_minutes"):
        load_config(tmp_path)

def test_a_one_minute_tick_is_allowed(tmp_path):
    write(tmp_path, GOOD.replace("tick_minutes = 15", "tick_minutes = 1"))
    assert load_config(tmp_path).schedule.tick_minutes == 1
