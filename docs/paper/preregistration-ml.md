# Pre-registration: ML decision models for short-horizon crypto trading

**Status: DRAFT, not yet committed.** Drafted 2026-12-01.
This file becomes binding only when it is committed **alone**, before any model
is fitted on any real price data. The commit timestamp is the proof. After that
commit, nothing below changes except through a dated amendment at the bottom.

All choices below were filled in by Claude as defaults, because the author asked
for a complete draft. They are the author's to review. The author must be able
to explain each one; change any you cannot defend **before** committing.

## 0. What the author already knows (disclosure)

The earlier Kestrel work replayed a rule on Bitstamp BTC data from about 2021
to 2026 (buy-and-hold +146% on BTC over that span) and looked at it. So no part
of 2021-2026 is untouched, and the author knows roughly how BTC and ETH moved
2018-2026. Pre-registration here protects against **tuning models to the test
data**. It does **not** protect against the author's prior knowledge of the
market path. The paper must say this.

## 1. Question and hypotheses

Question: do ML decision models add value over simple rules for short-horizon
long/flat crypto trading, after realistic costs, out of sample?

- **H1.** No ML model beats buy-and-hold on Sharpe ratio by the pass margin in
  both halves of the out-of-sample period.
- **H2.** Before costs, directional accuracy is above 50% but small; the edge is
  smaller than the round-trip cost.
- **H3.** Gradient boosting and the neural net do not beat logistic regression
  out of sample.

Each hypothesis is reported as supported or rejected, whichever happens.

## 2. Data (frozen before fitting)

- Source: Bitstamp via ccxt, public endpoint, no keys. Pairs: BTC/USD, ETH/USD.
- Raw frequency 1h, aggregated to 4h bars (00, 04, 08, 12, 16, 20 UTC).
- Sample: 2018-01-01 00:00 UTC to 2026-11-30 23:00 UTC (last complete month).
  Both pairs have non-zero-volume hourly bars from 2018-01-01 (checked
  2026-12-01: ETH/USD starts 2018-01-01; BTC/USD 2012 is ~75% zero-volume bars,
  and 2014 onward is clean, but BTC starts 2018 so both assets share a sample).
- Freeze: save the raw files, write `data/MANIFEST.sha256`, quote the hashes in
  the paper. Bars with zero volume are kept as-is and counted in the report.
  No outlier removal, no gap filling beyond carrying the previous close.
- No data after 2026-11-30 is used for anything.

## 3. Decision problem and label

- A decision is made at the close of every 4h bar. The position (long or flat,
  never short, never leveraged) is held for the next bar.
- Execution price: the close of the bar on which the decision is made.
  (Optimistic by construction; stated as a limitation.)
- Label: 1 if the next bar's log return is positive, else 0.
- Position rule: long if predicted probability `p > 0.5 + delta`, else flat.
  `delta` is 0 (primary) or 0.05 (cost-aware variant). Both are reported.

## 4. Features (fixed; no additions after this commit)

Computed at bar t from data up to and including bar t only, on 4h bars:
1. Cumulative log returns over the last 1, 2, 6, 12, 24 bars.
2. Realised volatility (std of 1-bar log returns) over 6 and 24 bars.
3. RSI(14).
4. Log distance of close to EMA(20), to EMA(50), and EMA(50) to EMA(200).
5. Log of volume over its trailing 24-bar mean.

Standardisation uses mean and std of the training window only.

## 5. Models

1. Logistic regression (L2). Grid: C in {0.01, 0.1, 1}.
2. Gradient-boosted trees. Grid: max depth in {2, 3}, trees in {100, 300},
   learning rate 0.05.
3. MLP. Grid: hidden layers in {(16), (32, 16)}, L2 alpha in {0.001, 0.01}.

Hyperparameters are picked on the last 20% (in time) of each training window.
Random seed fixed at 20261201; MLP and boosting are averaged over seeds
20261201 to 20261205. The grid is never widened after seeing results.

Library: scikit-learn (new dependency; pinned in `requirements.txt` at the
commit that adds it).

## 6. Walk-forward protocol

- Initial training window: 2018-01-01 to 2019-12-31.
- Out-of-sample period: **2020-01-01 to 2026-11-30**.
- Expanding window. Refit at the start of each calendar quarter; predict that
  quarter; roll forward.
- Embargo: the last 6 bars (1 day) of every training window are dropped.
- Halves: **H1 = 2020-01-01 to 2023-06-30**, **H2 = 2023-07-01 to 2026-11-30**.
- The test block is never read during fitting or hyperparameter selection;
  a unit test enforces this.

## 7. Baselines

1. Buy-and-hold over the same period.
2. Cash (always flat).
3. Kestrel's rule exactly as shipped at the commit hash recorded at run time
   (EMA 20/50 entry on 1h, EMA 50/200 regime filter on 4h, RSI and ATR filters,
   1.5 x ATR stop), with no re-tuning. Different cadence from the models;
   reported as context, not as a like-for-like comparator.
4. Random null per model: the model's own position series circularly shifted by
   a random offset, 1,000 times. Preserves time in market and turnover.

## 8. Costs and metrics

- Primary cost: **0.2% round trip** (0.1% charged on each change of position,
  on the amount traded). Sensitivity: 0.1% and 0.4% round trip. Also report the
  break-even cost for each model.
- No slippage or funding model (limitation).
- Metrics: net total return, annualised Sharpe (periods per year = 365 x 6,
  risk-free rate = 0, stated), max drawdown, trades per year, share of time in
  market, gross and net directional hit rate.

## 9. Pass bar and multiple-testing control

A model **passes** only if all hold at the primary cost:
1. Sharpe exceeds buy-and-hold's by at least **0.10** in **H1 and H2 separately**;
2. its random-shift null p-value is below 0.05 over the full out-of-sample
   period;
3. its Deflated Sharpe Ratio probability is at least 0.95, with the number of
   trials N = 12 (3 models x 2 values of delta x 2 assets). Also reported with
   N inflated by the full hyperparameter grid as a stricter check.

Block bootstrap for the Sharpe difference vs buy-and-hold: block length 42 bars
(7 days), 2,000 resamples, seed 20261201, 95% interval.

Trials counted: every model x delta x asset fitted is reported in one table,
whether good or bad. Nothing is dropped.

## 10. Regime split (report only, not a pass criterion)

Each out-of-sample bar is labelled by BTC's trailing 90-day return, known at
that time: above +20% bull, below -20% bear, otherwise sideways. Report net
return and Sharpe per regime for each model.

## 11. Tests required before the real run

Built on hand-worked fixtures only: features never change when future prices
change; the walk-forward splitter never lets a test row into training; cost
accounting on a known trade list; Sharpe, drawdown and DSR against hand
calculations; the circular-shift null preserves exposure and trade count.

## 12. Deviation policy

Any change after the commit is appended below as a dated amendment saying what
changed and why, and the paper reports both versions. Results are never
rewritten. If a run crashes, it is fixed and rerun with the same settings.

## 13. Amendments

**Amendment 1, 2026-12-01, written while building the code, before any real
price data was fetched or any model fitted.** These fill gaps the original left
open or correct one imprecise sentence. None changes a hypothesis, the data, the
period, the costs or the pass bar.

1. *Selection and refit.* Hyperparameters are chosen by log-loss on the
   validation slice using the first seed only; the winner is then refit on the
   full training window and its probabilities are averaged over the five seeds
   (logistic regression is deterministic and uses one).
2. *Fixed settings not stated before.* Boosting uses subsample 0.8; the MLP uses
   300 iterations at most and is not tuned for convergence (non-convergence
   warnings are counted and reported); logistic regression uses L2 with lbfgs.
3. *Dropped rows.* Training rows with any NaN feature (the first 199 bars) or no
   next-bar return (the last bar) are dropped. Test bars without a complete
   feature row are not traded.
4. *Section 7.4 wording.* A circular shift of a position series keeps time in
   market exactly and the number of trades to within one (a shift can split or
   join a position at the wrap-around), not "exactly".
5. *Deflated Sharpe inputs.* The variance of Sharpe ratios across trials is the
   sample variance of the per-period net Sharpe of the 12 reported strategies;
   skewness and kurtosis come from each strategy's own net returns. The strict
   variant sets N to the sum of grid sizes over the 12 strategies.
6. *Kestrel baseline.* Replayed at hourly cadence with indicator windows bounded
   to the last 1,000 hourly and 300 4h candles (linear cost; EMA seeding differs
   slightly from a full-history replay), 0.2% round-trip cost, annualised with
   8,760 periods a year. Context only.
7. *Annualisation.* 4h strategies use 2,190 periods a year; risk-free rate 0.
