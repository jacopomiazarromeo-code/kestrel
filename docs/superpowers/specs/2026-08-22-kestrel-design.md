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
| Fallback | Bitstamp public OHLCV, used automatically when Kraken fails twice in a row |
| Timeframes | `1h` (last 500 candles) and `4h` (last 300 candles) |
| Candle policy | Only **closed** candles feed decisions. The in-progress candle is discarded. |

Kraken is the primary because it is reliable from both the US and the EU and imposes no
key requirement on public market data. Fetch failures are retried with exponential backoff
(2s, 8s, 30s) before falling back.

**The fallback must support every timeframe the strategy uses, and this is checked at
startup rather than discovered during an outage.** Coinbase was the original choice and is
wrong: its granularities are 1m, 5m, 15m, 30m, 1h, 2h, 6h and 1d, with **no 4h**, so it
could serve the entry engine but never the regime filter. A fallback that silently cannot
answer half the strategy is worse than no fallback, because it only fails at the moment it
is finally needed. Bitstamp serves both 1h and 4h on BTC/USD and ETH/USD and was verified
against the live API before this was written.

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
    server.py       loopback-only HTTP: serves web/ and the read-only JSON API
    runner.py       wires the above together; the only module that knows about all of them
  web/
    index.html      the whole dashboard, one page
    kestrel.css     tokens and layout
    kestrel.js      fetch, render, inline-SVG chart drawing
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
| `test_server.py` | API payload shape, loopback-only binding, 404 on unknown paths |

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


---

## 12. The dashboard

Telegram answers "what now?" on the phone. The dashboard answers "do I believe it?" at the
desk: the same state, plus the history and the paper record behind it. It is served by the
already-running bot process, so there is nothing extra to start.

### 12.1 Design read

A single-user local operator console, read by the person who owns it, in glances, while doing
something else. Instrument-readout language: native CSS, system monospace, one amber accent.
Dials: variance 5 (disciplined, not artsy), motion 2 (near-static), density 8 (cockpit).

### 12.2 The thesis, and the one risk

Every crypto dashboard on earth screams: neon, glow, tickers, everything urgent. But Kestrel's
entire discipline is **waiting** — the regime filter exists to keep it out of the market most of
the time. So the interface commits to the opposite of the genre: **stillness is the resting
state, and the page should look like it is waiting.** Amber appears only when there is something
to act on. If everything is calm, the page is nearly monochrome, and that is information.

**The signature is the state line**: one full-width hairline under the header, the falcon's
altitude line. When both symbols are FLAT it sits still and dim. When a position is open it
carries a single slow travelling highlight, the only ambient motion anywhere on the page. It
encodes real state, readable from across the room, and under `prefers-reduced-motion` it
becomes a static amber line that says the same thing without moving.

**The risk being taken:** a trading dashboard whose loudest visual state is *inactivity*. If
Kestrel is doing its job, this page is boring most of the time. That is the point, and it is why
the design does not decorate the quiet.

### 12.3 Layout

Two full-width **lanes**, one per symbol, separated by hairlines. Not cards: at this density,
card chrome is noise, and the chart wants the width.

```
KESTREL                                    watching · last check 14:02:15 ET
════════════════════════════════════════════════════════════ state line
 BTC/USD                 ┌──────────────────────────────────────────────┐
 ▲ LONG                  │  candles · EMA20 · EMA50 · regime · markers  │
 $64,120.40              │                                     stop ┄┄┄ │
 +2.14% 24h              └──────────────────────────────────────────────┘
 stop $61,940 · conf 80
─────────────────────────────────────────────────────────────
 ETH/USD                 ┌──────────────────────────────────────────────┐
 ○ STAY OUT              │  candles · EMA20 · EMA50 · regime            │
 $3,240.11               │                                              │
 -0.42% 24h              └──────────────────────────────────────────────┘
 conf 35
─────────────────────────────────────────────────────────────
 PAPER LEDGER   +3.4%   6 trades   4 green   2 red      equity ∿∿∿∿∿
 signal history: time · symbol · action · price · confidence · result
```

Below 900px the lane collapses to a single column, readout above chart. Content is capped at
1400px and centred.

### 12.4 Colour

Locked tokens, all verified rather than eyeballed:

| Role | Hex | Contrast on `#0F172A` |
|---|---|---|
| Background | `#0F172A` | surface |
| Foreground | `#F8FAFC` | 17.06:1 |
| Muted text | `#94A3B8` | 6.96:1 |
| Accent (action, in-position) | `#F59E0B` | 8.31:1 |
| Bullish candle | `#26A69A` | 5.95:1 |
| Bearish candle | `#EF5350` | 5.12:1 |
| Hairline / border | `#334155` | structural |

Every text pair clears WCAG AA for body text. The bull/bear pair passes the full categorical
validation including colourblind separation (deutan ΔE 11.6, tritan 35.4, both above the ΔE 8
target). **One accent only** — amber. There is no second accent anywhere on the page.

Colour never carries meaning alone: bullish candles are **filled**, bearish are **hollow**, so
the chart survives both colourblindness and a black-and-white screenshot. Every action shows a
glyph plus the word (`▲ LONG`, `○ STAY OUT`), never a coloured dot on its own.

### 12.5 Type

**One family, two roles**: the system monospace stack (`ui-monospace, "SF Mono", Menlo,
monospace`). On this Mac that resolves to SF Mono, which is excellent, has genuine tabular
figures, loads in zero milliseconds, and works with the network unplugged.

That last part is a requirement, not a bonus: a webfont means a CDN, and a bot dashboard that
needs the internet to render its own fonts is broken by design. Hierarchy comes from size,
weight and spacing rather than from a second family, which suits a page that is entirely
numbers. Tabular figures mean prices do not jitter sideways as digits change.

The recommended pairing from the design database was Orbitron for display. Rejected: it is the
cyberpunk-crypto cliché that the same database lists under anti-patterns, and it is poor at the
small sizes that carry most of this page.

### 12.6 The chart

Hand-drawn inline SVG, no library, no CDN. At 168 candles this is well inside SVG's comfortable
range, and generating it directly means the styling matches the page exactly.

Per lane: candlesticks (filled bullish, hollow bearish), EMA-20 and EMA-50 as 2px lines
distinguished by solid vs dashed so they read without colour, the regime as a low-contrast
background band, ▲/▼ markers where past signals fired, and a dashed horizontal stop line when
LONG. Grid and axes are deliberately recessive. A crosshair with a tooltip gives exact OHLC on
hover, and the tooltip is keyboard reachable via arrow keys.

**One y-axis, always.** Price and volume are never overlaid on two scales.

Every chart has a **table view toggle** exposing the same OHLC data as a sortable table, which
is what makes the chart accessible rather than decorative.

### 12.7 States

- **Loading** — skeleton lanes matching the final geometry, never a spinner, never an empty axis frame.
- **Empty** — before any signal exists: "No signals yet. Kestrel has been watching for 3 hours."
  It states the situation and the elapsed time rather than showing a blank panel.
- **Stale** — if the bot has not fetched successfully in over 2 hours, a banner says so and the
  numbers are dimmed, so old data can never be mistaken for current data.
- **Error** — if the API is unreachable, the page says the bot is not running and gives the
  command to start it.

### 12.8 Copy rules

Visible strings are plain and functional. No marketing voice, no cute labels, no version stamps,
no scroll cues, no decorative separators. **Zero em-dash characters in anything the page
renders** — a regular hyphen or a restructured sentence instead. Errors state the cause and the
fix; empty states state the situation and what happens next.

### 12.9 Motion

Two animations, both justified, and nothing else:

1. The state-line highlight, which encodes in-position vs waiting.
2. A 150ms crossfade when a number changes, which tells the eye something updated.

Both collapse under `prefers-reduced-motion`. There is no scroll animation, no parallax, no
decorative pulse.

### 12.10 Serving it

`server.py` uses only the standard library and binds to **`127.0.0.1:8765`, never `0.0.0.0`** —
this page shows positions and history, and it has no login because it is not reachable off the
machine. Binding it to a public interface would be the single worst change anyone could make to
this project, so the bind address is hardcoded rather than configurable.

The API is read-only: `GET /api/state`, `/api/candles?symbol=`, `/api/ledger`. No endpoint
mutates anything, so the dashboard cannot break the bot. Unknown paths return 404 and no
directory listing is served. The page polls every 15 seconds and pauses polling when the tab is
hidden.

### 12.11 What it deliberately is not

No login, no settings UI, no trade buttons, no "connect exchange" flow. The dashboard is a
window, and a window is not a cockpit. Configuration stays in `config.toml`, where it can be
diffed and versioned.


---

## 13. Starting it: the double-click and the boot

Two separate mechanisms, deliberately. **The bot starts by itself and stays invisible. The
dashboard opens only when asked.** Nothing steals focus at login.

### 13.1 The LaunchAgent (automatic, silent)

`~/Library/LaunchAgents/com.kestrel.bot.plist`, with `RunAtLoad` and `KeepAlive`, running
`python3 -m kestrel run`. It starts at every login, restarts if the process dies, and never
opens a window. Standard out and standard error are redirected into `logs/`.

Being a LaunchAgent rather than a LaunchDaemon is correct here: it runs as the user, with the
user's environment and network access, which is what a personal tool wants. A daemon would run
before login as root and gains nothing.

### 13.2 `Kestrel.command` (the double-click)

A single executable script in the project root, with an alias on the Desktop. Its job is one
sentence: **make the dashboard appear, and say clearly why if it cannot.**

What it does, in order:

1. **Is the server answering?** `curl` the loopback API with a 2-second timeout. If yes, skip to
   step 4. Everything below is the not-running path.
2. **Is the LaunchAgent installed?** If the plist is missing, write it and `launchctl bootstrap`
   it. This makes the first double-click also perform the one-time install, so there is no
   separate setup script to forget about.
3. **Start it and wait.** `launchctl kickstart` the job, then poll the API for up to 10 seconds.
   Polling for readiness rather than sleeping a fixed number of seconds means the browser never
   opens on a page that is not being served yet.
4. **Open the browser** at `http://127.0.0.1:8765`.
5. **Close its own Terminal window** via AppleScript, so a double-click leaves no debris. The
   window is closed only on the success path.

**On failure the window stays open** and prints what went wrong plus the last 20 lines of the
log. A launcher that silently vanishes when it fails is worse than no launcher, because it
teaches you to distrust the double-click. The specific failure it must name well is a missing
or malformed `.env`, since that is the one thing the user has to supply by hand.

The script is `chmod +x` and uses `set -euo pipefail`. It reads the port from `config.toml`
rather than hardcoding 8765 in a second place.

### 13.3 Uninstalling

`python -m kestrel uninstall` unloads and removes the LaunchAgent and says what it removed. It
leaves `state.json`, `ledger.jsonl`, and the logs alone, because the paper record is the part
worth keeping and deleting a user's history without asking is not a thing an uninstaller should
do. It prints the paths so they can be removed by hand.
