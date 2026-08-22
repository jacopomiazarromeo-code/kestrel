# Kestrel — design spec

**Date:** 2026-08-22
**Status:** approved (design), pending implementation plan

A crypto signal bot. It watches BTC and ETH around the clock, decides whether the
mechanical rules say to be in or out, and messages the result to Telegram on a fixed
schedule and whenever the decision changes.

Kestrel **never places a trade and never touches an exchange account.** It reads public
market data and sends notifications. Any actual buying or selling is done by the user,
by hand, on their own judgement. The output is an indicator reading, not financial advice.

---

## 1. Goals

1. Tell the user what the rules currently say about BTC and ETH: BUY, HOLD, SELL, or STAY OUT.
2. Message that on a 6-hour cadence, with a chart, so the user can judge the market themselves.
3. Message immediately when the decision changes, so the user is never acting on stale information.
4. Keep an honest paper record, so after a few weeks the user knows whether the signals are
   worth acting on — before any money is at risk.
5. Start on its own at every boot and keep running without supervision.

### Non-goals

- Executing trades, holding API keys with trade permissions, or touching funds.
- Short positions. Long or flat only.
- More than two symbols.
- Predicting price. The bot reports what indicators say and nothing more.

---

## 2. Market and data

| Item | Choice |
|---|---|
| Symbols | `BTC/USD`, `ETH/USD` |
| Source | `ccxt` → Kraken public OHLCV (no API key, no account) |
| Fallback | Coinbase public OHLCV, used automatically when Kraken fails twice in a row |
| Timeframes | `1h` (last 500 candles) and `4h` (last 300 candles) |
| Candle policy | Only **closed** candles feed decisions. The in-progress candle is discarded. |

Kraken is the primary because it is reliable from both the US and the EU and imposes no
key requirement on public market data. Fetch failures are retried with exponential backoff
(2s, 8s, 30s) before falling back.

---

## 3. Strategy

Two layers. The slow layer decides whether trading is allowed at all; the fast layer decides
the moment.

### 3.1 Indicators

Pure functions over lists of floats, no dataframe library:

- `ema(values, period)` — seeded with the SMA of the first `period` values.
- `rsi(closes, period)` — Wilder smoothing.
- `atr(highs, lows, closes, period)` — Wilder smoothing.

### 3.2 Regime filter — 4h candles

- `BULL` when `ema50 > ema200` **and** `close > ema200`
- `BEAR` when `ema50 < ema200` **and** `close < ema200`
- `NEUTRAL` otherwise

No BUY is ever issued outside `BULL`. This filter is the main defence against the
noise-flipping that a pure 1-hour system produces.

### 3.3 Entry engine — 1h candles

Computed on the last closed 1h candle:

- `cross_up` — `ema20` crossed above `ema50`
- `cross_down` — `ema20` crossed below `ema50`
- `rsi_ok` — `rsi14 <= 75` (refuses to buy something already vertical)
- `alive` — `atr14 / close >= 0.25%` (refuses crossovers that happen inside dead chop)

### 3.4 State machine

Per symbol, state is `FLAT` or `LONG`, plus `entry_price` and `stop_price`.

**When FLAT:**
- `BUY` if `regime == BULL` and `cross_up` and `rsi_ok` and `alive`
  → `LONG`, `entry_price = close`, `stop_price = close - 1.5 * atr14`
- otherwise `STAY OUT`

**When LONG:**
- `SELL` if any of: `cross_down`, `regime == BEAR`, or `close <= stop_price` → `FLAT`
- otherwise `HOLD`, and ratchet the stop: `stop_price = max(stop_price, close - 1.5 * atr14)`.
  The stop only ever rises.

There are exactly two paths out of `LONG`, and they must not double-fire. The candle-close
path above runs once per closed 1h candle. Separately, every 15-minute tick compares the
**live price** against `stop_price`; if it is breached, `SELL` is emitted immediately and the
position is booked at the live price. Whichever path fires first wins, and the resulting
`FLAT` state means the other cannot fire again for that position.

**Stop timing is deliberately asymmetric.** Entries are evaluated only on closed 1h candles —
slow and deliberate. The stop is evaluated against the **live price on every 15-minute tick**,
because a risk control that lags by up to 55 minutes is not a risk control. Slow to enter,
fast to protect.

### 3.5 Confidence score

An explainable 0–100 sum, not a probability of profit:

| Condition | Points |
|---|---|
| Regime `BULL` (`NEUTRAL` = 10, `BEAR` = 0) | 30 |
| `ema20 > ema50` on 1h | 20 |
| `close > ema50` on 4h | 15 |
| `rsi14` between 45 and 70 | 15 |
| `atr14 / close` between 0.25% and 2% | 10 |
| Last 1h close above the previous one | 10 |

---

## 4. Paper ledger

Every emitted action is appended to `ledger.jsonl` — one JSON object per line with timestamp,
symbol, action, price, confidence, and regime. Closed round-trips (BUY→SELL) are scored as
percentage return.

Every routine report carries one line, for example:

> `Paper P&L since 22 Aug: +3.4% over 6 trades — 4 green, 2 red`

The ledger is hypothetical and says so in the message. Its job is to let the user find out
whether the strategy is worth acting on without risking anything to find out.

---

## 5. Messages

### 5.1 Routine report

Sent at **08:00, 14:00, 20:00, 02:00 America/New_York**. DST is handled by matching wall-clock
hours via `zoneinfo`, never by a fixed UTC offset. The 02:00 report is sent with Telegram's
`disable_notification` flag — delivered, but silent.

One `sendPhoto` call: a single PNG with two stacked panels (BTC above, ETH below), with the
report text as the caption. The caption is kept under Telegram's 1024-character limit; if it
would exceed it, the photo is sent with a short caption and the full text follows as a
separate message.

Chart panel contents, per coin:
- Last 168 closed 1h candles (7 days), drawn as candlesticks
- `ema20` and `ema50` overlaid
- Regime shaded as a background tint (green / red / grey)
- Markers where past signals fired inside the window (▲ BUY, ▼ SELL), read from the ledger
- Dashed horizontal line at the current stop when `LONG`
- Panel title: `BTC/USD · $64,120 · +2.1% 24h · LONG`

Dark theme, 1200×675 px.

Caption contents: per coin — action, confidence, price, 24h change, regime, stop level;
then the ledger line; then a one-line reminder that this is a mechanical signal, not advice.

**Missed slots.** If the Mac was asleep at a scheduled time, the report is sent on the next
tick after wake, marked `⏰ late — scheduled 14:00, sent 15:22`. If several slots were missed
(machine closed for a weekend), only the most recent is sent, noting how many were skipped.

### 5.2 Change alert

Fires the moment a symbol's action differs from the last action emitted for that symbol.
Always with sound, at any hour. Text only, no chart — it should arrive fast and read in
two seconds:

> `⚡ BTC/USD — STAY OUT → BUY at $64,120`
> `EMA20 crossed above EMA50, regime BULL, RSI 58. Confidence 80. Stop $61,940.`

Cooldown: at most one change alert per symbol per hour, as a guard against pathological
flip-flopping.

### 5.3 Startup message

On every start — including every boot — Kestrel sends one short line confirming it is alive,
naming the symbols it is watching and the current action for each. This is how the user knows
the boot hook actually worked, rather than assuming it did. It is sent silently, and is not a
change alert: it does not touch the cooldown or the ledger.

### 5.4 Health alert

If no successful market fetch has happened for over 2 hours, one alert is sent saying the bot
is blind. Repeated at most once per 6 hours until data returns. Silence must never be
mistaken for "nothing is happening".

---

## 6. Architecture

```
~/Desktop/Kestrel/
  kestrel/
    __main__.py     CLI entry
    config.py       loads config.toml + .env, validates, fails loud on bad config
    market.py       ccxt fetch, retry, fallback, closed-candle filtering
    indicators.py   ema / rsi / atr — pure functions, no I/O
    signals.py      regime, entry engine, state machine, confidence — pure, no I/O
    ledger.py       append-only signal log and P&L math
    state.py        persistent state, atomic writes
    chart.py        two-panel PNG renderer
    notifier.py     Telegram sendMessage / sendPhoto, retry queue
    scheduler.py    tick clock, report slots, missed-slot catch-up, DST
    runner.py       wires the above together; the only module that knows about all of them
  tests/
  logs/
  config.toml
  .env.example
  com.kestrel.bot.plist
```

The split exists so that `indicators.py` and `signals.py` — where all the logic that can be
wrong lives — are pure functions with no network, no clock, and no file access. They are
fully testable with a list of numbers. Everything with a side effect is pushed to the edges.

**Dependencies:** `ccxt`, `matplotlib`, `numpy`, `requests`. Deliberately no pandas — the
indicator math is short enough to write directly, and a smaller dependency set means fewer
install problems on Python 3.14.

### 6.1 Data flow, one tick

```
runner tick (every 15 min)
  → market.fetch()  ──fails──→ retry ×3 → fallback exchange → health check
  → signals.decide(candles_1h, candles_4h, prior_state)  [pure]
  → state changed?  → ledger.append() + notifier.change_alert()
  → report slot due or missed? → chart.render() + notifier.report()
  → state.save()  [atomic]
```

### 6.2 Persistence

- `state.json` — per symbol: position, entry price, stop price, last emitted action and its
  timestamp; plus last report slot sent and last successful fetch time.
- `ledger.jsonl` — append-only signal history.

Both written atomically (temp file + `os.replace`) so a crash mid-write cannot corrupt them.
A corrupt or missing `state.json` is recovered by starting `FLAT` on all symbols and logging
loudly, never by crashing on boot.

### 6.3 Running at boot

A **launchd LaunchAgent** at `~/Library/LaunchAgents/com.kestrel.bot.plist` with `RunAtLoad`
and `KeepAlive`. This is the macOS-native mechanism: it survives reboot and logout and
restarts the process if it dies. cron is not used — it cannot express "run at boot and keep
alive", and it is deprecated on macOS.

All scheduling lives inside the single process rather than in four separate launchd calendar
entries, so there is one state file, one log, and one place where time is reasoned about.

Logs go to `logs/kestrel.log`, rotated at 5 MB, 3 kept.

---

## 7. Configuration

`config.toml` holds everything tunable — exchange, symbols, report hours, silent hours, tick
interval, and every strategy parameter (EMA periods, RSI ceiling, ATR multiplier, chop floor,
cooldowns). No magic numbers in code.

`.env` holds `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` only. It is gitignored, never written
to the Obsidian vault, and never logged. `.env.example` ships with empty placeholders.

---

## 8. CLI

| Command | Purpose |
|---|---|
| `python -m kestrel run` | The daemon loop. What launchd starts. |
| `python -m kestrel once` | One check, printed to stdout, sends nothing. For testing. |
| `python -m kestrel report` | Force a full report now, including the chart. |
| `python -m kestrel test-telegram` | Verify token and chat ID work. |
| `python -m kestrel chat-id` | Print the chat ID of whoever last messaged the bot. |
| `python -m kestrel backtest --days 90` | Run the strategy over history and print hypothetical results. |

`backtest` matters as much as `run`: it answers whether the rules have ever worked before the
user waits weeks to find out live.

---

## 9. Failure handling

| Failure | Behaviour |
|---|---|
| Exchange fetch fails | Retry 3× with backoff, then fall back to Coinbase, then skip the tick |
| Blind > 2 hours | One health alert, repeated at most every 6 hours |
| Telegram send fails | Queued in memory, retried on the following ticks, dropped after 6 hours |
| Machine asleep at report time | Report sent late on next tick, marked late |
| Corrupt `state.json` | Reset to FLAT, logged loudly, bot continues |
| Bad config | Fails at startup with a specific message, does not run half-configured |

---

## 10. Testing

| File | Covers |
|---|---|
| `test_indicators.py` | EMA, RSI, ATR against hand-computed fixtures |
| `test_signals.py` | Every state transition, driven by synthetic candle series |
| `test_ledger.py` | P&L math, append and read, empty-ledger case |
| `test_state.py` | Atomic write, corrupt-file recovery |
| `test_scheduler.py` | Slot detection, missed-slot catch-up, DST boundaries |
| `test_notifier.py` | Message formatting, caption length limit, retry queue |

No test touches the network or the real Telegram API. `market.py` and `notifier.py` are mocked
at their boundaries. Indicators and signals need no mocking at all — that is the point of
keeping them pure.

---

## 11. Risks, stated plainly

- **The strategy will lose on many signals.** EMA crossovers whipsaw. The regime filter and
  chop guard reduce this; they do not remove it. The paper ledger and the backtest exist so
  this is measured rather than assumed.
- **A laptop is not a server.** When the Mac sleeps, Kestrel sleeps. Missed-slot catch-up and
  the blind-alert cover this honestly, but a signal that fires at 03:00 with the lid shut is
  seen at breakfast.
- **Free public data can be wrong or absent.** Hence the fallback exchange and the health alert.
- **This is not financial advice.** Kestrel reports arithmetic on public prices. Position
  sizing, whether to act at all, and every consequence of acting belong to the user.
