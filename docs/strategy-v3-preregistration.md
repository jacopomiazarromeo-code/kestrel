# Strategy v3 (equities): pre-registration

Written and committed **before** any result was computed.

This is the third attempt. That fact changes the standard of proof, and the
change is written into the rules below rather than left to my judgement later.

## Why the bar is higher this time

Every strategy tested raises the chance that one looks good by luck. Two have
already been tested and rejected. If I now run strategies until one passes and
report that one, the result means nothing, and it would be the exact failure I
warned about in the v1 report.

So: **four strategies, fixed now, all four reported.** Not the best of four.
All four, with their failures, whatever comes out.

## Universe, and why ETFs rather than individual stocks

11 sector SPDRs, plus IWM, EFA, EEM, TLT, IEF, GLD, with SHY as the cash proxy.
SPY is the benchmark and is not tradable by the strategies.

Individual stocks were rejected on purpose. A list of today's S&P 500 members is
a list of companies that survived and won, so backtesting on it means
backtesting on a universe selected for having gone up. There is no clean way to
reconstruct historical index membership from free data. Sector and asset-class
ETFs almost never delist, so the survivorship problem that badly contaminates
the crypto universe is much smaller here. This is the single biggest
methodological improvement over v1 and v2.

All prices are **dividend-adjusted**. SPY yields roughly 1.5% a year and over
thirty years reinvested dividends are most of the answer. Price-only closes
would understate every benchmark and flatter any strategy that sits in cash.

## The four strategies

Each is a published, named result with independent out-of-sample evidence, and
each is structurally different from the others and from what already failed.
Parameters are the standard published ones and are used unchanged.

- **S1 cross-sectional momentum (12-1).** Rank by trailing 12-month return
  skipping the most recent month, hold the top third equal-weight, monthly.
  Jegadeesh and Titman. Note this is **relative ranking**, structurally
  different from v2's time-series momentum, which used the absolute sign and
  failed.
- **S2 low volatility.** Hold the third with the lowest trailing 12-month
  volatility, equal weight, monthly. The low-volatility anomaly.
- **S3 dual momentum.** If SPY's 12-month return beats SHY's, hold whichever of
  SPY and EFA has the higher 12-month return; otherwise hold IEF. Antonacci's
  Global Equity Momentum, a specific published tactical rule.
- **S4 risk parity.** Inverse-volatility weights across all eligible assets,
  always invested, monthly. Not a timing rule at all: the control that shows how
  much of any result is allocation rather than prediction.

## Costs

5 basis points per side, so 0.1% round trip. Realistic for liquid ETFs including
spread. Zero-cost results reported alongside only so cost sensitivity is visible.

## Failure conditions, all pre-committed

A strategy is reported as a **failure** unless it clears every one of these:

1. **Beats SPY buy-and-hold on Sharpe** over the common full period.
2. **Survives the static-blend null.** It must beat a static mix of SPY and cash,
   matched to the strategy's own realised volatility, on Sharpe *and* on total
   return. This is the test that killed v2, where all the machinery turned out to
   reproduce simple under-investment.
3. **Holds up in both halves** of the sample, split at the midpoint. A result
   present in only one half is not a result.
4. **Margin, not a hair.** Given four strategies are being tested, a Sharpe edge
   smaller than 0.10 over the relevant benchmark counts as a tie, and a tie is a
   failure. v2 passed its condition by 0.01 and I called it a failure anyway;
   this writes that judgement into the rules in advance.

## What I expect, recorded so I cannot claim otherwise afterwards

I expect all four to fail condition 1 or 2. SPY total return has been
extraordinarily hard to beat, sector rotation is heavily arbitraged, and the
low-volatility and momentum premia documented in the literature have decayed
substantially since publication. If one does pass, my first assumption will be
that something is wrong with my implementation, and I will look for the bug
before believing the result.

## Known limits

- Sector ETFs are themselves diversified baskets, so a rotation strategy has
  less dispersion to work with than single stocks would. This makes the test
  cleaner but the potential edge smaller.
- XLRE (2015) and XLC (2018) start late and enter point-in-time.
- Closing prices, no slippage beyond the flat cost, no tax.
- One data vendor.

Not investment advice. This measures how rules behaved on past data.
