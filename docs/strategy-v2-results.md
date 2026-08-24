# Strategy v2: results

Rules were fixed in advance in `strategy-v2-preregistration.md`, committed
before anything ran. Nothing below was tuned. No parameter was searched.

**Verdict: v2 does not work either. The signal adds nothing.**

It is a better piece of engineering than v1 and it no longer loses money, but
the thing it produces can be reproduced, slightly better, by holding a fixed
fraction of a basket and never trading at all.

## What was built

94 Bitstamp USD pairs with enough history, 88 after requiring a full signal plus
volatility window. Point in time eligibility, so nothing is traded before it
existed. Signal is the sign of the trailing 252-day return, the canonical
12-month time-series-momentum lookback used unchanged. Inverse-volatility
sizing scaled to a 15% annualised target, capped at 100% exposure and 20% per
asset. Monthly rebalance. 0.2% round trip.

The engineering worked as intended. The 15% volatility target produced 15.2%
realised in the holdout. Turnover was 9.3x over four and a half years, so costs
moved the result by 1.1 percentage points, against 29 points in v1. Position
count went from v1's 6 to 10 trades to **773 position-months**, which was the
entire point of adding assets.

## The holdout, 2022-01 to 2026-08

Read once, after the design period, with no rule changed afterwards.

| | total | CAGR | vol | Sharpe | max DD | ret/DD |
|---|---|---|---|---|---|---|
| TSMOM vol-targeted | +13.8% | +2.8% | 15.2% | 0.26 | -20.6% | 0.14 |
| Equal-weight basket | +18.5% | +3.7% | 16.2% | 0.31 | -28.0% | 0.13 |
| BTC buy and hold | +63.4% | +11.2% | 51.1% | 0.46 | -66.8% | 0.17 |

Against the pre-committed failure conditions:

1. **Beat the basket on return per unit of drawdown.** 0.14 against 0.13.
   Technically passed, by one hundredth. On Sharpe it went the other way, 0.26
   against 0.31. This is a tie, and reporting a 0.01 margin as a win would be
   the exact self-deception this exercise was built to avoid.
2. **At least 50 position-months.** 773. Passed comfortably, and this is the one
   genuine improvement over v1.
3. **Survive removing the best asset.** Removing BTC moves it from +13.8% to
   +13.1%, ret/DD unchanged at 0.14. Passed cleanly. Unlike v1, where one trade
   was the whole result, no single asset carries this.

So on the conditions as written, it scraped through. Then a further test killed
it.

## The test that killed it

Every sub-period showed the same shape: TSMOM moved in the same direction as the
basket, about 70% as far.

| | TSMOM | basket | BTC |
|---|---|---|---|
| 2022 bear | -14.5% | -19.9% | -65.1% |
| 2023-24 recovery | +48.2% | +72.7% | +460.1% |
| 2025-26 to date | -11.7% | -15.9% | -20.1% |

Ratio to the basket: 0.73, 0.66, 0.74. A signal that times anything should show
a ratio that varies with regime. A constant ratio means no timing is happening,
only a reduction in size. So the null hypothesis is: hold a fixed fraction of
the basket, permanently, with no signal and no trading.

| holdout 2022-2026 | total | max DD | vol | Sharpe |
|---|---|---|---|---|
| TSMOM, full machinery | +13.8% | -20.6% | 15.2% | **0.26** |
| static 70% basket / 30% cash, no signal | +14.0% | -20.2% | 11.3% | **0.31** |

The no-signal mix matches it on return, matches it on drawdown, and beats it on
Sharpe. Correlation with the basket is 0.847, beta 0.80.

Everything the strategy does - the 252-day momentum filter, the inverse
volatility weighting, the volatility targeting, the monthly rebalance, 9.3x of
turnover and every dollar of cost - reproduces something you get for free by
holding less.

## What this means

The apparent risk reduction is real but it is not skill. It is what happens when
you are invested about 70% of the time instead of 100%. You can buy that same
reduction with a savings account and no software.

Two serious attempts now say the same thing. v1 lost money through a stop that
decided every exit. v2 does not lose money, but its output is indistinguishable
from static under-investment. Neither found an edge.

That is not a surprising result. Momentum on the most liquid, most watched
assets in crypto is the most heavily arbitraged signal in the market, and it is
available to everyone with a chart. The prior on a retail-accessible trend rule
generating alpha there should have been low, and the data agrees.

## Honest limits, which cut against the strategy, not for it

- **Survivorship.** The universe is the coins that still trade on Bitstamp
  today. The ones that went to zero and were delisted are invisible. This
  inflates the basket and the strategy alike, so the real numbers for both are
  worse than shown.
- **One venue, closing prices, no slippage beyond the flat 0.2%.**
- Some pairs returned truncated history from the exchange, so they entered the
  universe later than they should have. That makes the test more conservative,
  not less.

## What I would and would not do next

Not worth doing: tuning the lookback, adding indicators, trying a different
stop. That is a search for a number that fits this history, and it is how the
first version came to exist.

Worth considering, in order of honesty:

1. **Accept the finding.** If the goal is less drawdown, hold less. It is free,
   it is instant, and it measurably beat the strategy that tried to be clever
   about it.
2. **Keep Kestrel as a monitor.** It never places a trade. Its defensible job is
   telling you what the regime is and what your exposure would look like, not
   telling you when to buy.
3. If research continues, the places an edge could plausibly still exist are
   structurally different from this: cross-sectional rather than time-series,
   funding rates and basis rather than price, or illiquid assets where the
   arbitrage is harder. All are considerably more work and none is promised to
   pay.

I am not a licensed financial adviser and none of this is investment advice. It
is a measurement of how some rules behaved on past data, and past behaviour of a
trading rule is weak evidence about its future in either direction.
