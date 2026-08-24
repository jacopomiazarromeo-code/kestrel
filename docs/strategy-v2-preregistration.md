# Strategy v2: pre-registration

Written **before** any result was computed. Committed before the backtest ran,
so the rules below cannot be quietly adjusted afterwards to suit the output. If
a later document contradicts this one, this one is the record of what was
actually decided in advance.

The point of this file is that the previous strategy's failure was not a
parameter problem, so the fix is not a parameter search. Everything below is
either taken unchanged from published work or forced by an existing constraint.

## What v1 established, and why v2 is shaped this way

- The live 1h/4h configuration lost -35.2% on BTC across 185 trades while
  holding returned +145.6%. The mechanism was identified: at 1.5x ATR on hourly
  candles the stop, not the trend signal, decided essentially every exit.
- Slowing to daily candles flipped the sign but did not beat holding, and the
  apparent wins rested on 6 to 10 trades. One ETH trade was most of the result.
- Two assets cannot settle the question. Ten trades is not a sample. **The
  single biggest available improvement is more assets, and it is statistical
  rather than clever.**

## Hypothesis

Time-series momentum, applied unchanged to a new asset class, produces a
positive risk-adjusted return after costs, and reduces drawdown relative to
holding.

This is a real hypothesis because it can fail. The pre-committed failure
conditions are at the bottom.

## Rules, fixed in advance

### Universe
- All Bitstamp USD spot pairs, **excluding** stablecoins (USDT, USDC, PYUSD,
  RLUSD, USDG, XSGD), fiat crosses (EUR, GBP, SGD) and the gold token PAXG.
  These are excluded because they are not the asset class under test, not
  because of anything observed about their returns.
- **Point in time entry.** An asset becomes eligible only on the first date it
  has at least 252 days of its own history. Nothing is traded before it
  existed, and no asset's eligibility depends on anything that happened after
  the date being simulated.

### Signal
- **Sign of the trailing 252-day return.** Long if positive, flat if not.
- 252 days is the canonical 12-month time-series-momentum lookback from
  Moskowitz, Ooi and Pedersen (2012). It is used **unchanged**. It was not
  selected for crypto, not shortened because "crypto moves faster", and not
  compared against alternatives before being adopted. If a textbook parameter
  works on an asset class it was not designed for, that means something. If it
  has to be tuned to work, that means something too, and the something is worse.

### Position sizing
- **Inverse volatility.** Each held asset is weighted by `1 / sigma_i`, where
  `sigma_i` is its annualised 60-day realised volatility, then all weights are
  scaled so the portfolio targets **15% annualised volatility**.
- Rationale, decided in advance: v1's in-or-out binary was the crudest possible
  sizing. Volatility scaling is the standard remedy and does not require
  predicting anything.
- Total exposure is **capped at 100%**. No leverage, ever. If the vol target
  would imply more than fully invested, the portfolio is fully invested and no
  more.
- Per-asset weight capped at **20%**, so no single coin can become the result.

### Rebalance and constraints
- **Monthly**, on the first trading day of each month. Canonical for TSMOM, and
  low turnover is what keeps costs survivable. v1 died of turnover.
- **Long or flat only.** No shorts. This is an existing Kestrel constraint, not
  a new choice.
- Cash earns **0%**. No money-market return is assumed.

### Costs
- **0.2% round trip**, charged on the traded weight at each rebalance, not on
  the whole portfolio. Same figure used in the v1 study.
- Results are reported at 0% as well, only so the cost sensitivity is visible.
  The 0.2% number is the one that counts.

### Benchmarks
1. BTC buy and hold.
2. Equal-weight buy and hold of the **same point-in-time universe**, rebalanced
   monthly. This is the benchmark that matters: it isolates whether the timing
   signal adds anything, as opposed to simply being exposed to a basket of
   assets that went up.

### Periods
- **Design period 2017-01 to 2021-12**, used only to confirm the implementation
  runs and the accounting balances.
- **Holdout 2022-01 to 2026-08**, computed and read **once**. No rule is changed
  after seeing it. If I change anything after looking at the holdout, that
  invalidates the holdout and I must say so explicitly in the report.

## Known biases I cannot remove, stated up front

- **Survivorship.** Bitstamp lists the pairs that exist today. Coins that
  collapsed and were delisted are absent, so the universe is the set that
  survived. This biases every crypto cross-sectional backtest upward and I
  cannot correct it with this data source. It is the single largest reason to
  discount whatever follows. Choosing a time-series signal (each asset against
  its own history) rather than a cross-sectional ranking of winners reduces the
  sensitivity to it, but does not eliminate it.
- **One venue.** One order book, one set of prices.
- **Closing prices.** No intrabar fills, no slippage beyond the flat cost.
- **No borrow, funding or tax** modelling.

## Pre-committed failure conditions

I will report the strategy as a failure, and recommend against it, if in the
holdout period any of the following holds:

1. It does not beat the equal-weight buy-and-hold benchmark on **return per unit
   of max drawdown**. Beating BTC alone is not sufficient; beating the basket is
   the test of whether the signal does anything.
2. Its results depend on fewer than **50 position-months** in total. Below that
   the sample cannot distinguish skill from luck, whatever the return says.
3. Removing the single best-performing asset flips the conclusion. If one coin
   is the result, there is no result.

If it passes all three, the honest claim is still only "this survived one
holdout on one venue with a survivorship-biased universe", not "this earns
money".
