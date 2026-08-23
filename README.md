# Kestrel

A crypto signal bot. It watches BTC and ETH, decides long or flat from mechanical
rules, and messages Telegram every 6 hours and whenever the signal changes.

**Kestrel never places a trade.** It reads public prices and sends notifications.
Any buying or selling is done by you, by hand. What it outputs is an indicator
reading, not financial advice.

## Setup

1. `pip3 install -r requirements.txt`
2. Message [@BotFather](https://t.me/botfather) on Telegram, send `/newbot`, and copy the token.
3. Send your new bot any message so it has a chat to reply to.
4. `cp .env.example .env`, paste the token in, then run `python3 -m kestrel chat-id`
   and paste the chat id in too.
5. `python3 -m kestrel test-telegram` to confirm it works.
6. Double-click `Kestrel.command`. It installs the login agent and opens the dashboard.

## Before you trust it

```bash
python3 -m kestrel backtest --days 90
```

Read the buy-and-hold column beside the strategy column. Then let the paper ledger
run for two weeks and look at it again.

## Commands

| Command | What it does |
|---|---|
| `python3 -m kestrel run` | The daemon loop. What the login agent starts. |
| `python3 -m kestrel once` | One check, printed, sends nothing. |
| `python3 -m kestrel report` | Force a full report now. |
| `python3 -m kestrel backtest --days 90` | Replay the rules over history. |
| `python3 -m kestrel uninstall` | Stop starting at login. Keeps your history. |

The dashboard is at `http://127.0.0.1:8765`, reachable only from this machine.
