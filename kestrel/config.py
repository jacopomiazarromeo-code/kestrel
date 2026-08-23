"""Load and validate configuration. Fails loudly rather than running half-configured."""
from __future__ import annotations
import tomllib
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class ConfigError(Exception):
    """Configuration is missing or invalid. The message names the exact problem."""


@dataclass(frozen=True)
class MarketCfg:
    exchange: str
    fallback_exchange: str
    symbols: list[str]


@dataclass(frozen=True)
class ScheduleCfg:
    timezone: str
    report_hours: list[int]
    silent_hours: list[int]
    tick_minutes: int


@dataclass(frozen=True)
class StrategyCfg:
    regime_timeframe: str
    regime_fast: int
    regime_slow: int
    entry_timeframe: str
    entry_fast: int
    entry_slow: int
    rsi_period: int
    rsi_max_entry: float
    atr_period: int
    atr_stop_mult: float
    min_atr_pct: float


@dataclass(frozen=True)
class AlertsCfg:
    change_cooldown_minutes: int
    blind_alert_after_hours: int
    port: int


@dataclass(frozen=True)
class Config:
    market: MarketCfg
    schedule: ScheduleCfg
    strategy: StrategyCfg
    alerts: AlertsCfg
    telegram_token: str
    telegram_chat_id: str
    root: Path


def _read_env(path: Path) -> dict[str, str]:
    """Minimal .env reader. No dependency, no shell semantics, no export lines."""
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def _section(data: dict, name: str) -> dict:
    if name not in data:
        raise ConfigError(f"config.toml is missing the [{name}] section")
    return data[name]


def _build(cls, data: dict, name: str):
    """Build a dataclass from a config section, converting TypeError to ConfigError."""
    try:
        return cls(**data)
    except TypeError as exc:
        raise ConfigError(f"config.toml section [{name}] has missing or unexpected keys: {exc}") from exc


def load_config(root: Path) -> Config:
    toml_path = root / "config.toml"
    if not toml_path.exists():
        raise ConfigError(f"config.toml not found at {toml_path}")
    try:
        data = tomllib.loads(toml_path.read_text())
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"config.toml is not valid TOML: {exc}") from exc

    m, s, st, a = (_section(data, n) for n in ("market", "schedule", "strategy", "alerts"))

    try:
        ZoneInfo(s["timezone"])
    except (ZoneInfoNotFoundError, KeyError) as exc:
        raise ConfigError(
            f"schedule.timezone is missing or unknown: {s.get('timezone')!r}"
        ) from exc

    schedule = _build(ScheduleCfg, s, "schedule")
    if schedule.tick_minutes < 1:
        raise ConfigError(
            f"schedule.tick_minutes must be at least 1, not {schedule.tick_minutes}. "
            "A zero or negative tick makes the loop spin without pausing and "
            "hammers the exchange."
        )

    strategy = _build(StrategyCfg, st, "strategy")
    if strategy.regime_fast >= strategy.regime_slow:
        raise ConfigError("strategy.regime_fast must be smaller than strategy.regime_slow")
    if strategy.entry_fast >= strategy.entry_slow:
        raise ConfigError("strategy.entry_fast must be smaller than strategy.entry_slow")

    env = _read_env(root / ".env")
    token = env.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = env.get("TELEGRAM_CHAT_ID", "").strip()
    if not token:
        raise ConfigError(
            "TELEGRAM_BOT_TOKEN is empty. Create a bot with @BotFather, then put the "
            "token in .env next to config.toml."
        )
    if not chat_id:
        raise ConfigError(
            "TELEGRAM_CHAT_ID is empty. Message your bot once, then run: "
            ".venv/bin/python -m kestrel chat-id"
        )

    return Config(
        market=_build(MarketCfg, m, "market"),
        schedule=schedule,
        strategy=strategy,
        alerts=_build(AlertsCfg, a, "alerts"),
        telegram_token=token,
        telegram_chat_id=chat_id,
        root=root,
    )
