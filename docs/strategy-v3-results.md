# Strategy v3 (equities): results

All four strategies from `strategy-v3-preregistration.md`, reported as
promised. Nothing was tuned, nothing was added after seeing results, and no
strategy was dropped.

**Verdict: all four fail.** Three of them beat SPY over the full period, and
they fail anyway, because the entire edge comes from one half of the sample.

## Full period, 2000-2026

| | total | CAGR | vol | Sharpe | max DD |
|---|---|---|---|---|---|
| S1 cross-sectional momentum 12-1 | +969.0% | +9.3% | 16.3% | 0.63 | -37.3% |
| S2 low volatility | +471.7% | +6.8% | 10.1% | **0.70** | -36.6% |
| S3 dual momentum (GEM) | +623.4% | +7.7% | 15.2% | 0.57 | -39.8% |
| S4 risk parity | +640.4% | +7.8% | 13.0% | 0.64 | -35.0% |
| SPY buy and hold | +744.2% | +8.3% | 19.3% | 0.51 | -55.2% |

On the face of it three strategies clear SPY on Sharpe by the required margin,
and three clear the static-blend null. That looks like a result. It is not.

## Why it is not a result: the two halves disagree completely

| | 2000-2013 | | 2013-2026 | |
|---|---|---|---|---|
| | Sharpe | vs blend | Sharpe | vs blend |
| S1 momentum | 0.51 | **+0.28** | 0.77 | -0.11 |
| S2 low vol | 0.53 | **+0.30** | 0.95 | +0.06 |
| S3 dual momentum | 0.56 | **+0.33** | 0.57 | -0.32 |
| S4 risk parity | 0.50 | **+0.28** | 0.84 | -0.05 |
| SPY | 0.23 | | 0.89 | |

In the first half every strategy beat SPY enormously, because SPY earned a
Sharpe of 0.23 across two crashes of 39% and 51%. In the second half **not one
of them beats the static blend by the required margin**, and three of them lose
to it outright. Pre-committed condition 3 says a result present in only one half
is not a result. All four fail it.

S2 low volatility is the only one that does not clearly lose in the second half:
Sharpe 0.95 against SPY's 0.89, with a max drawdown of -14.2% against -33.7%.
That is a 0.06 edge. Condition 4 was written in advance precisely for this
moment: with four strategies tested, an edge under 0.10 is a tie, and a tie is a
failure. I am not going to promote it now because it is the best of the four.
Being the best of four is what a lucky one looks like.

## What these strategies actually are

| period | SPY | xs momentum | low vol | dual momentum | risk parity |
|---|---|---|---|---|---|
| dot-com bust | -38.9% | -23.1% | -15.9% | -3.0% | -16.5% |
| 2008 crisis | -50.7% | -12.5% | -9.6% | +10.6% | -26.3% |
| COVID crash | -20.0% | -12.8% | -4.6% | -20.0% | -14.0% |
| 2022 bear | -18.6% | +2.7% | -5.2% | -24.7% | -12.6% |
| 2013-2019 bull | +152.3% | +89.6% | +89.4% | +61.1% | +84.7% |
| 2023-2026 bull | +111.8% | +68.7% | +33.8% | +81.9% | +60.3% |

Every one of them loses less in every crash and captures less in every rally.
That is crash insurance, and like insurance it has a premium: you pay it in the
years nothing goes wrong. Whether it looks like alpha depends entirely on how
many crashes fall inside your sample window. 2000-2013 contained two, so they
looked brilliant. 2013-2026 contained one moderate one, so they looked like a
drag.

Dual momentum deserves a specific warning. It is the most widely marketed of the
four, and it was the worst: it lost **more** than SPY in 2022 (-24.7% against
-18.6%) because it rotated into bonds exactly when bonds were also falling, and
it gave no protection at all in the COVID crash because a 12-month signal cannot
turn that fast.

## The same answer for the third time

- v1: lost money outright, because a tight stop decided every exit.
- v2: stopped losing, but was indistinguishable from holding 70% of a basket.
- v3: four published equity strategies. All reduce drawdown, all reduce return,
  none produces an edge that survives both halves of the sample.

Three different asset classes, three different strategy families, one consistent
structural finding: **these rules change how much risk you carry, not how much
you earn per unit of it.** That is not a bug in any of them. It is what
long-or-flat, price-based rules do.

## What is actually true, and might be useful

Reducing drawdown is real and reproducible. S2 low volatility cut the worst loss
from -55% to -37% over the full period, and from -34% to -14% in the second half.
If large drawdowns are the thing you want to avoid, these rules do avoid them.
They just take the returns with them, which is why none of them beat the honest
benchmark of simply holding less of the index.

That is the whole finding, across all three attempts: **you can buy lower risk,
cheaply and reliably. You cannot buy higher risk-adjusted return with rules this
simple, and neither could I.**

## Limits

Sector ETFs are already diversified, so there is less dispersion for a rotation
rule to exploit than single stocks would offer. Dividend-adjusted closes, one
vendor, 5 bps per side, no tax, no slippage beyond the flat cost. The ETF
universe has far less survivorship bias than the crypto one, which is why this
test is more trustworthy than v1 and v2, and it still found nothing.

Not investment advice, and I am not a licensed adviser. This is a measurement of
how published rules behaved on past data.
