# Kestrel

A crypto signal bot. It watches BTC and ETH, decides long or flat from mechanical
rules, and messages Telegram every 6 hours and whenever the signal changes.

**Kestrel never places a trade.** It reads public prices and sends notifications.
Any buying or selling is done by you, by hand. What it outputs is an indicator
reading, not financial advice.

## Setup

Kestrel runs out of a virtualenv in this folder. The login agent it installs
points at `.venv/bin/python`, so that is the interpreter every command below
uses too. A system `python3` will not have the dependencies.

1. `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
2. Message [@BotFather](https://t.me/botfather) on Telegram, send `/newbot`, and copy the token.
3. Send your new bot any message so it has a chat to reply to.
4. `cp .env.example .env`, paste the token in, then run `.venv/bin/python -m kestrel chat-id`
   and paste the chat id in too.
5. `.venv/bin/python -m kestrel test-telegram` to confirm it works.
6. Double-click `Kestrel.command`. It installs the login agent and opens the dashboard.

## Before you trust it

```bash
.venv/bin/python -m kestrel backtest --days 90
```

Read the buy-and-hold column beside the strategy column. Then let the paper ledger
run for two weeks and look at it again.

## Commands

| Command | What it does |
|---|---|
| `.venv/bin/python -m kestrel run` | The daemon loop. What the login agent starts. |
| `.venv/bin/python -m kestrel once` | One check, printed, sends nothing. |
| `.venv/bin/python -m kestrel report` | Force a full report now. |
| `.venv/bin/python -m kestrel backtest --days 90` | Replay the rules over history. |
| `.venv/bin/python -m kestrel install` | Start at login. What `Kestrel.command` runs for you. |
| `.venv/bin/python -m kestrel uninstall` | Stop starting at login. Keeps your history. |

The dashboard is on loopback only, at the port set by `alerts.port` in
`config.toml` (`http://127.0.0.1:8765` unless you change it). It is not
reachable from any other machine.

## Research: do ML models beat simple rules?

This repository also holds a pre-registered study of three machine-learning models
on 4-hour BTC and ETH bars, 2018 to 2026. None of the 12 strategies passed the bar
fixed in advance.

| What | Where |
|---|---|
| Paper | [docs/paper/ml-trading-draft.md](docs/paper/ml-trading-draft.md) |
| Pre-registration | [docs/paper/preregistration-ml.md](docs/paper/preregistration-ml.md) |
| Results | [results/ml/results.md](results/ml/results.md), with full detail in [results.json](results/ml/results.json) |
| Code | `kestrel/research/`, tests in `tests/research/` |
| Data hashes | [data/crypto/MANIFEST.sha256](data/crypto/MANIFEST.sha256) |

The study was run on Python 3.14. To check the code, run the tests:

```bash
.venv/bin/python -m pytest tests/research
```

The raw Bitstamp files are not included. To download them again:

```bash
.venv/bin/python scripts/fetch_crypto.py
```

This rewrites the manifest with the hashes of your download. Run
`git diff data/crypto/MANIFEST.sha256` afterwards: no output means your files are
identical to the ones used in the paper. If Bitstamp has revised its history they
will differ, and so may the results.

Then run the study, which overwrites the files in `results/ml/`:

```bash
.venv/bin/python scripts/run_ml_study.py
```

## License

[MIT](LICENSE).
