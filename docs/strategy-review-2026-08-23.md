# Should Kestrel's strategy change?

Short answer: yes, the shipped strategy should stop running. It is not
underperforming, it is losing money on purpose, and the mechanism is
identifiable. But the slower replacement does not beat buy and hold either, and
anyone who tells you otherwise is reading six trades as if they were evidence.

## What was measured, and how

- 9.5 years of Bitstamp OHLCV: daily from 2017, 4h from 2019, 1h from 2021.
  Kraken was tried first and refused: it serves at most 720 candles per
  timeframe no matter what limit or `since` you pass.
- The real engine. Every replay below calls `kestrel.signals.decide`, not a
  reimplementation. The harness was checked against `kestrel/backtest.py` on
  identical inputs and reproduced it exactly (1 trade, -0.65%, hold +26.80%).
- Returns compound, and a 0.2% round trip is charged. The shipped backtest does
  neither, which flatters a high turnover strategy specifically.
- One continuous replay per configuration over the whole history, with regime
  attribution done by slicing the resulting equity curve. An earlier pass sliced
  the history instead and had to be thrown away: restarting each window flat
  force closes open positions and makes slow configurations look inert.
- Four configurations, each a hypothesis fixed before any result was seen. No
  grid search. Config B reuses the exact period numbers the live config already
  ships and only moves them to a slower timeframe, so nothing about it was
  chosen by looking at an outcome.

| | regime | entry | stop |
|---|---|---|---|
| A (live) | 4h EMA 50/200 | 1h EMA 20/50 | 1.5 x ATR(14) |
| B | weekly EMA 10/30 | daily EMA 20/50 | 1.5 x ATR(14) |
| C | weekly EMA 10/30 | daily EMA 20/50 | 3.0 x ATR(14) |
| D | daily EMA 50/200 | daily EMA 20/50 | 3.0 x ATR(14) |

## The live strategy is affirmatively harmful

Common span, 2021-01 to 2026-08, identical history for all four, 0.2% round trip:

| symbol | config | trades | strategy | hold | strat dd | hold dd | in market |
|---|---|---|---|---|---|---|---|
| BTC | A live | 185 | **-35.2%** | +145.6% | -50.5% | -77.2% | 4.8% |
| BTC | B | 9 | +14.2% | +140.2% | -19.9% | -76.7% | 6.9% |
| BTC | C | 10 | +96.8% | +140.2% | -28.0% | -76.7% | 20.6% |
| BTC | D | 10 | +96.8% | +140.2% | -28.0% | -76.7% | 20.6% |
| ETH | A live | 184 | **-17.2%** | +151.2% | -36.9% | -81.4% | 5.3% |
| ETH | B | 5 | +44.3% | +215.4% | -23.9% | -79.3% | 5.7% |
| ETH | C | 6 | +129.2% | +215.4% | -32.3% | -79.3% | 10.9% |
| ETH | D | 6 | +129.2% | +215.4% | -32.3% | -79.3% | 10.9% |

369 trades across both symbols over 5.6 years is enough to conclude something.
The live configuration has negative expectancy, and it is not a close call.

The trade anatomy says why:

| symbol | win rate | avg win | avg loss | best | worst |
|---|---|---|---|---|---|
| BTC A | 30% | +1.91% | -1.11% | +18.3% | -3.2% |
| ETH A | 33% | +2.79% | -1.49% | +11.9% | -5.8% |

A 30% win rate is survivable only if wins are several times the size of losses.
Here they are roughly the same size. BTC expectancy is
`0.30 x 1.91 - 0.70 x 1.11 = -0.20%` per trade, and 185 trades of that is the
-35% almost exactly. Fees are not a footnote either: without them BTC is -6.1%,
with them -35.2%. Turnover is the whole cost.

## The stop is the defect, and it can be shown directly

The suspicion was that a 1.5x ATR stop sits inside ordinary noise. That is
correct, and it is more specific than "too tight": **the stop, not the signal,
is deciding almost every exit.**

Holding everything else constant on the daily configuration and varying only the
stop multiplier, the number of entries never changes, because entries are set by
how many EMA cross ups occur in a BULL regime. Only the exits move:

| stop | entries | exits by stop | exits by trend signal |
|---|---|---|---|
| 1.0 x ATR | 12 | **12** | 0 |
| 3.0 x ATR | 12 | 10 | 2 |
| 5.0 x ATR | 12 | 2 | **10** |

At the tight setting the trend signal never gets to decide anything. Every
position is ejected by the stop before the thesis it was opened on can play out.
That is the whipsaw, stated mechanically.

The same effect shows up in the trade sizes. B and C differ in nothing but the
multiplier:

| | avg win | avg loss | best |
|---|---|---|---|
| BTC B (1.5x) | +22.39% | -3.92% | +51.5% |
| BTC C (3.0x) | +58.91% | -6.77% | +172.2% |
| ETH B (1.5x) | +15.66% | -4.53% | +33.9% |
| ETH C (3.0x) | +110.07% | -6.75% | +287.2% |

Losses grow by about 1.7x. Wins grow by 2.6x to 7x. The tight stop was not
controlling risk, it was severing winners.

## What does not help: the weekly regime filter

C and D are identical on the common span and identical again in the late half,
on both symbols. Swapping a weekly EMA 10/30 regime for a daily EMA 50/200 one
changes nothing that matters. The proposal to move to "daily candles under a
weekly regime filter" is half right: the daily entry is what helps, the weekly
filter is decoration.

## Nothing here beats buy and hold, and that is not fixable

Regime attribution over 6 month slices, config C, 0.2% round trip:

| | BTC bull | BTC flat | BTC bear | ETH bull | ETH flat | ETH bear |
|---|---|---|---|---|---|---|
| beat hold | 1 of 7 | 3 of 5 | **6 of 6** | 0 of 6 | 2 of 6 | **5 of 5** |
| strategy | +39.5% | +2.7% | -7.1% | +52.7% | -3.3% | -2.3% |
| hold | +140.7% | -1.9% | -33.7% | +150.7% | -2.7% | -44.7% |

This is the shape of every trend following system ever built. It wins in falling
markets by being in cash, roughly coin flips in flat ones, and loses in rising
ones because any time spent flat is time not compounding. Since crypto's history
is dominated by a few enormous rallies, holding wins overall.

The one honest argument for the slower configuration is risk, not return. It
captured about two thirds of BTC's move and 60% of ETH's while taking roughly
40% of the drawdown, so return per unit of drawdown is better than holding on
both symbols. Whether that trade is worth making is a preference, not a fact.

## Why I do not trust the good numbers

Read this section before acting on anything above.

- **Six to ten trades.** Config C's entire ETH result rests on 6 trades with an
  average win of +110% and a best of +287%. One trade is most of the answer.
  That is not an edge, it is a trend follower being present for one rally.
- **The stop result does not hold up out of sample on ETH.** Widening the stop
  helps BTC in both halves and helps ETH in the early half, but in the late half
  ETH gets monotonically worse as the stop widens, from -8.6% at 1.0x to -19.7%
  at 5.0x. A real effect would not reverse.
- **Widening the stop mostly just disables it.** At 5x, 10 of 12 exits are the
  trend signal. The limit of "widen the stop" is "delete the stop", which is a
  different system, not a tuned one.
- **The 3.0 value is not validated.** It was picked as a contrast to 1.5, not
  searched for. The sweep exists only to show the effect is a broad slope rather
  than a spike, and it should not be read as a recommendation of any number.

## Recommendation

1. **Turn the live signals off, or stop acting on them.** This is the only
   conclusion the sample size actually supports. 369 trades, negative on both
   symbols, and the loss mechanism is structural rather than bad luck.
2. **If a strategy stays, change two things and only two:** move the entry to
   daily candles, and stop letting the stop be the binding exit. Drop the weekly
   regime filter, since it demonstrably does nothing.
3. **Do not tune the stop multiplier against this history.** The direction is
   supported, the value is not. Pick it from something structural, for example a
   multiple wide enough that the stop is not the exit reason on a majority of
   trades, and then leave it alone.
4. **Reframe what Kestrel is for.** It never places a trade, it sends
   notifications. On this evidence its defensible product is "the regime has
   turned, your drawdown risk just changed", not "buy now". The regime layer is
   the part that works; the per trade entry timing on 1h candles is the part that
   loses money.
5. **Two of the backtest's reporting defects are now fixed; one remains.** It used
   to label its output with the requested day count rather than the data
   received, so `--days 90` reported on about 28 days, and it compared a sum of
   arithmetic per trade returns against a compounded buy and hold. Both were
   corrected during the branch review, and the header now reads
   `Backtest over 30 days of candles (90 asked for; exchanges cap how much
   history one request returns)` with both figures compounded. What remains by
   design is that it charges no fees or slippage, and that is exactly the
   assumption that hides this strategy's real problem: on the live configuration,
   adding a 0.2% round trip moves BTC from -6.1% to -35.2%.

## Caveats on this analysis

Closing prices only, so no intrabar stop fills and no slippage beyond the flat
0.2%. One venue's order book. Survivorship is not an issue for BTC and ETH but
the conclusion should not be extended to other pairs. Weekly candles were
resampled from daily rather than fetched, because Bitstamp's weekly endpoint
returned a single row. Above all: past behaviour of a two EMA crossover system
over one asset class's history is weak evidence about its future, in either
direction.
