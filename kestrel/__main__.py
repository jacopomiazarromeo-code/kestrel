"""Command line entry points."""
from __future__ import annotations
import argparse
import logging
import logging.handlers
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _log_setup(root: Path) -> None:
    (root / "logs").mkdir(exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        root / "logs" / "kestrel.log", maxBytes=5_000_000, backupCount=3
    )
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[handler, logging.StreamHandler(sys.stdout)],
    )


def _build(root: Path):
    from kestrel.config import load_config
    from kestrel.market import MarketFeed
    from kestrel.notifier import Notifier
    from kestrel.runner import Runner
    from kestrel.server import DashboardData

    cfg = load_config(root)
    data = DashboardData(state_path=root / "state.json",
                         ledger_path=root / "ledger.jsonl")
    feed = MarketFeed(cfg.market)
    notifier = Notifier(cfg.telegram_token, cfg.telegram_chat_id)
    return cfg, Runner(cfg, feed, notifier, data), data


def cmd_run(root: Path) -> int:
    from kestrel.market import check_timeframes
    from kestrel.server import serve

    cfg, runner, data = _build(root)
    check_timeframes(
        cfg.market, [cfg.strategy.entry_timeframe, cfg.strategy.regime_timeframe]
    )
    serve(data, cfg.alerts.port, root / "web")
    runner.run_forever()
    return 0


def cmd_once(root: Path) -> int:
    _, runner, _ = _build(root)
    runner.tick()
    for symbol, position in runner.state.positions.items():
        print(f"{symbol}: {runner.state.last_action.get(symbol)} "
              f"position={position.state} stop={position.stop_price}")
    return 0


def cmd_report(root: Path) -> int:
    _, runner, _ = _build(root)
    runner.state.last_report_slot = None
    runner.tick()
    print("report sent")
    return 0


def cmd_test_telegram(root: Path) -> int:
    cfg, runner, _ = _build(root)
    ok = runner.notifier.send_text("Kestrel test message. If you can read this, "
                                   "the token and chat id are correct.")
    print("sent" if ok else "failed, check the token and chat id in .env")
    return 0 if ok else 1


def cmd_chat_id(root: Path) -> int:
    """Print the chat id of whoever last messaged the bot."""
    import requests
    from kestrel.config import ConfigError, load_config

    try:
        token = load_config(root).telegram_token
    except ConfigError:
        env = (root / ".env").read_text() if (root / ".env").exists() else ""
        token = next((l.split("=", 1)[1].strip() for l in env.splitlines()
                      if l.startswith("TELEGRAM_BOT_TOKEN=")), "")
    if not token:
        print("No TELEGRAM_BOT_TOKEN in .env yet.")
        return 1
    try:
        response = requests.get(
            f"https://api.telegram.org/bot{token}/getUpdates", timeout=20)
        updates = response.json().get("result", [])
    except Exception as exc:
        # The token lives in the URL path, and str() of a requests/urllib3
        # error embeds the URL it was trying to reach. An unhandled one here
        # would also print a traceback to stderr, which under launchd is a log
        # file. Only the exception type is ever shown.
        print(f"Could not reach Telegram ({type(exc).__name__}). Check your "
              f"connection and the token in .env.", file=sys.stderr)
        return 1
    if not updates:
        print("No messages yet. Send your bot any message, then run this again.")
        return 1
    chat = updates[-1].get("message", {}).get("chat", {})
    print(f"TELEGRAM_CHAT_ID={chat.get('id')}   (chat with {chat.get('first_name', '?')})")
    return 0


def cmd_backtest(root: Path, days: int) -> int:
    from kestrel.backtest import run_backtest

    print(run_backtest(root, days))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="kestrel", description="Crypto signal bot.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "once", "report", "test-telegram", "chat-id",
                 "install", "uninstall"):
        sub.add_parser(name)
    back = sub.add_parser("backtest")
    back.add_argument("--days", type=int, default=90)

    args = parser.parse_args()
    _log_setup(ROOT)

    from kestrel.config import ConfigError

    try:
        if args.command == "run":
            return cmd_run(ROOT)
        if args.command == "once":
            return cmd_once(ROOT)
        if args.command == "report":
            return cmd_report(ROOT)
        if args.command == "test-telegram":
            return cmd_test_telegram(ROOT)
        if args.command == "chat-id":
            return cmd_chat_id(ROOT)
        if args.command == "backtest":
            return cmd_backtest(ROOT, args.days)
        if args.command in ("install", "uninstall"):
            from kestrel.agent import install, uninstall

            return install(ROOT) if args.command == "install" else uninstall(ROOT)
    except ConfigError as exc:
        print(f"Configuration problem: {exc}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
