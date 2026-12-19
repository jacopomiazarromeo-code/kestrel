# Do machine-learning decision models beat simple rules for short-horizon crypto trading? A pre-registered, cost-aware test

Jacopo Miazar Romeo

## Abstract

Many papers report that machine-learning models can predict short-term price
moves. Fewer report how many models were tried, what trading costs were charged,
or whether the result held in both halves of the test period. We test three
decision models (logistic regression, gradient-boosted trees and a small neural
network) on 4-hour Bitcoin and Ethereum bars from 2018 to 2026, using
walk-forward evaluation and a 0.2% round-trip cost. The pass bar was fixed before
any model was fitted: beat buy-and-hold on Sharpe ratio by 0.10 in both halves of
the out-of-sample period, beat a random-timing null, and survive a Deflated
Sharpe correction for the number of trials. None of the 12 strategies passed.
Every one trailed buy-and-hold on Sharpe ratio in both halves. Nine of the 12 did
beat the random-timing null, so the models carry some timing information, but it
is small: hit rates were 52.4% to 54.2%, in a sample where about 51% of bars rose.
The round-trip cost at which net Sharpe reaches zero ranged from 0.115% to 0.322%,
on either side of the 0.2% charged. The more complex models did not consistently
beat logistic regression.

## 1. Introduction

A trading rule can look good for three different reasons: it found something
real, it was tuned to the past, or it was the best of many that were tried. Only
the first is useful. Machine-learning models make the other two easy, because
they have many settings and are cheap to rerun.

This paper is a controlled test of one narrow question: for a saver who can only
be long or in cash, do ML models add value over simple rules at a 4-hour
horizon, after costs? We do not search for a profitable strategy. We fix the
models, features, costs, test period and pass bar in advance, report every
strategy evaluated, and accept a failure if that is what the data show.

The question comes from a practical failure. The author built a notification
bot, Kestrel, that watches Bitcoin and Ethereum using a moving-average crossover
with a trend filter. It never trades. In a backtest on Bitstamp data the rule
lost to simply holding (about -35% against +146% on BTC, 2021 to 2026). That
backtest harness was not committed and cannot be rerun today, so the number is
used here only as motivation, not as evidence. The lesson that carried over is
procedural: write the rules down before looking at results.

**Contributions.** (1) A fully specified protocol for evaluating short-horizon ML
trading models, committed before any model was fitted. (2) A complete table of
every strategy evaluated. (3) A direct comparison of simple and complex models
under the same costs and the same test. (4) Code, a frozen-data manifest and a
single command that produces the results tables.

## 2. Related work

**Multiple testing and backtest overfitting.** Bailey and López de Prado (2014)
propose the Deflated Sharpe Ratio, which adjusts a Sharpe ratio for the number
of strategies tried and for non-normal returns. Bailey et al. (2016) estimate the
probability of backtest overfitting with combinatorial cross-validation. Harvey,
Liu and Zhu (2016) argue that, after so many factors have been tested on equity
returns, a new one should clear a t-ratio of about 3 instead of 2. We use the
first as our main correction and take the other two as the reason for it.

**Validation in finance.** López de Prado (2018) argues that ordinary
cross-validation leaks information in financial time series and proposes purging
and embargoing. We use walk-forward evaluation with an embargo, which matches how
a live system would be refitted.

**ML for return prediction.** Gu, Kelly and Xiu (2020) compare ML methods for
measuring US equity risk premia and find that trees and neural networks do best,
which they trace to nonlinear interactions between predictors. Fischer and Krauss
(2018) apply LSTM networks to S&P 500 constituents from 1992 to 2015 and report
that they outperform memory-free classifiers before costs; from 2010 on, they find
profitability after costs fluctuating around zero. Both study equity
cross-sections, not 4-hour crypto bars, so neither settles our question.

**ML for crypto.** Alessandretti et al. (2018) build daily portfolios from 1,681
cryptocurrencies between November 2015 and April 2018. Their ML strategies beat
a simple moving-average baseline and stay profitable on average for fees up to
0.2%. Sebastião and Godinho (2021) study Bitcoin, Ethereum and Litecoin at daily
frequency, with a test sample from April 2018 to March 2019, and report annualised
returns of 9.62% (Ethereum) and 5.73% (Litecoin) for their best ensemble after a
0.5% round-trip cost.

The closest study to ours is Bysik and Ślepaczuk (2026), a preprint that tests
XGBoost, LSTM and iTransformer on about 70,000 hourly BTC/USDT observations in a
27-fold walk-forward protocol. They charge 0.1% per position change, the same rate
as our primary cost. Their sign-based strategies fail at that cost. A filter that
trades only when the forecast is large relative to the cost restores profits in
selected configurations, but none of the filtered strategies they compare with
buy-and-hold beats it significantly on Sharpe ratio after a multiple-testing
correction.

**What this paper adds.** We do not claim to be the first to test ML on crypto
after costs. The contribution is the protocol: a pass bar committed in advance
that requires both halves of the out-of-sample period, a random-timing null, and
a trial count reported in full, applied to simple and complex models side by
side.

## 3. Data

The data are hourly OHLCV bars for BTC/USD and ETH/USD from Bitstamp, aggregated
to 4-hour bars, from 2018-01-01 to 2026-11-30 (the last complete month before the
run). Both assets share the 2018 start because ETH/USD hourly data begin on that
date. Each file has 78,144 hourly rows, which make 19,536 4-hour bars. Ten BTC
hours and 15 ETH hours have zero volume and were kept.

The raw files were frozen before any model was fitted, and the run script refuses
to start if their SHA-256 hashes do not match the committed manifest:

- `BTCUSD_1h.json`: `7d066e8e4bb970c2352bab719a3bcc119b647db66548a675b5f73ac98921a66c`
- `ETHUSD_1h.json`: `d53b8cd179fafa774bd759dc4b43372327194d8d6bedbad9b6cda7f186933dba`

## 4. Methods

**Task.** At each 4-hour close, choose long or flat for the next 4 hours. The
label is 1 if the next return is positive. The position is long if the predicted
probability exceeds 0.5 + delta, with delta 0 or 0.05. Three models, two values of
delta and two assets give 12 strategies.

**Features.** There are 12, all computed from data up to and including the current
bar: cumulative log returns over 1, 2, 6, 12 and 24 bars; realised volatility over
6 and 24 bars; RSI(14); the log distance of the close from its 20-bar and 50-bar
EMA, and of the 50-bar from the 200-bar EMA; and log volume relative to its
24-bar mean. Features are standardised with the training window's mean and
standard deviation.

**Models.** Each model has a small grid fixed in advance:

- L2-regularised logistic regression, with C in {0.01, 0.1, 1};
- gradient-boosted trees, with depth in {2, 3}, 100 or 300 trees, learning rate
  0.05 and subsample 0.8;
- a multilayer perceptron (MLP), with hidden layers (16) or (32, 16), L2 penalty
  in {0.001, 0.01} and at most 300 iterations.

Settings are chosen by log-loss on the last 20% of each training window, and the
winner is refitted on the whole window. Boosting and MLP probabilities are averaged
over five fixed random seeds.

**Walk-forward.** The first training window is 2018-2019. It then expands, and the
models are refitted each calendar quarter to predict that quarter, giving 28
folds. A one-day embargo (6 bars) separates training from test. The out-of-sample
period is 2020-01-01 to 2026-11-30, split into a first half (to 2023-06-30) and a
second half (from 2023-07-01).

**Costs.** The primary cost is 0.2% per round trip, charged as 0.1% of the amount
traded at each position change. Sensitivity runs use 0.1% and 0.4% per round trip.

**Baselines.** Buy-and-hold, cash, and Kestrel's rule as shipped. Each strategy is
also compared with a random-timing null: its own position series, circularly
shifted by a random offset 1,000 times. A shift keeps time in market exactly and
the number of trades to within one, so the null pays essentially the same costs.

**Metrics.** Sharpe ratios are annualised with 2,190 four-hour periods a year and a
zero risk-free rate. A trade is one entry, so trades per year counts round trips.
The hit rate is the share of bars on which the model's predicted direction
(probability above or below 0.5) was right; it does not depend on delta.

**Pass bar.** A strategy passes only if, at the 0.2% cost, (i) its Sharpe ratio
beats buy-and-hold's by at least 0.10 in the first half and in the second half,
(ii) its random-timing p-value is below 0.05, and (iii) its Deflated Sharpe
probability is at least 0.95 with N = 12 trials. A stricter version, reported but
not part of the bar, sets N = 44 by counting every grid setting behind the 12
strategies.

**Uncertainty.** We use a paired block bootstrap (7-day blocks, 2,000 resamples)
for the Sharpe difference against buy-and-hold.

**Hypotheses.** Three were written in advance. **H1:** no ML model beats buy-and-hold
on Sharpe ratio by the pass margin in both halves. **H2:** before costs,
directional accuracy is above 50% but small, and the edge is smaller than the
round-trip cost. **H3:** gradient boosting and the neural network do not beat
logistic regression out of sample.

**Pre-registration.** The order of events is recorded in the repository:

| step | commit | date |
|---|---|---|
| Protocol, committed alone | `0d64c933d1b173e50934b23ed7f0faaa7535775a` | 2026-12-01 |
| Code and Amendment 1 | `849c29497f65191fc49136fca79ed318aa06dfdc` | 2026-12-02 |
| Data freeze | `873c4c36fd9a524a0d12b4ad4bf07d16dafb8645` | 2026-12-04 |
| Results of the 2026-12-07 run | `29bb4b2a5bf674b91d5fbaecc2d2434b387027c1` | 2026-12-08 |

Amendment 1 was written while building the code, before the study's price data
was downloaded. It fills gaps in the protocol (for example, how settings are
selected and how the Deflated Sharpe inputs are computed) and changes no
hypothesis, cost, period or pass criterion.

**Departures in reporting.** The protocol calls the two halves H1 and H2; this paper
says "first half" and "second half" to avoid a clash with the hypothesis names. The
protocol also asks for gross and net hit rates, but the pipeline computed only the
gross rate, so only that is reported.

## 5. Results

The study was run once, on 2026-12-07, and its output is committed unchanged.
Nothing was retuned, added or dropped afterwards. Each strategy has 15,154
out-of-sample bars. "Margin" means a strategy's Sharpe ratio minus buy-and-hold's
over the same half.

### 5.1 Pass bar

**None of the 12 strategies passed.**

- *Beat buy-and-hold by 0.10 in both halves.* All 12 failed, and all 24 margins are
  negative. The closest is ETH logistic regression with delta 0.05 in the second
  half (-0.08); in the first half the same strategy sits at -0.71.
- *Beat the random-timing null (p < 0.05).* Nine of 12 passed. The three that
  failed all have delta 0: BTC logistic regression (p = 0.286), ETH logistic
  regression (0.125) and ETH gradient boosting (0.052). Seven of the nine sit at
  1/1001, the smallest p-value that 1,000 shifts can give.
- *Deflated Sharpe probability of at least 0.95.* All 12 failed. The highest is
  0.28 (ETH logistic regression, delta 0.05), or 0.13 under the stricter count.

**Table 1. The 12 strategies against the pass bar (0.2% round-trip cost).** DSR is
the Deflated Sharpe probability, with N = 12 and, in the strict column, N = 44.

| asset | model | delta | net Sharpe | margin, 1st half | margin, 2nd half | null p | DSR | DSR strict | passed |
|---|---|---|---|---|---|---|---|---|---|
| BTC | logistic | 0.00 | -0.59 | -1.02 | -2.11 | 0.286 | 0.00 | 0.00 | no |
| BTC | logistic | 0.05 | 0.06 | -0.71 | -1.01 | 0.002 | 0.06 | 0.02 | no |
| BTC | boosting | 0.00 | -0.65 | -0.88 | -2.50 | 0.001 | 0.00 | 0.00 | no |
| BTC | boosting | 0.05 | -0.88 | -0.84 | -3.42 | 0.001 | 0.00 | 0.00 | no |
| BTC | MLP | 0.00 | -0.55 | -0.83 | -2.26 | 0.001 | 0.00 | 0.00 | no |
| BTC | MLP | 0.05 | -0.37 | -0.42 | -2.69 | 0.001 | 0.00 | 0.00 | no |
| ETH | logistic | 0.00 | -0.36 | -0.89 | -1.82 | 0.125 | 0.00 | 0.00 | no |
| ETH | logistic | 0.05 | 0.43 | -0.71 | -0.08 | 0.002 | 0.28 | 0.13 | no |
| ETH | boosting | 0.00 | -0.47 | -0.96 | -1.99 | 0.052 | 0.00 | 0.00 | no |
| ETH | boosting | 0.05 | -0.12 | -0.45 | -1.98 | 0.001 | 0.02 | 0.00 | no |
| ETH | MLP | 0.00 | 0.01 | -0.46 | -1.53 | 0.001 | 0.05 | 0.01 | no |
| ETH | MLP | 0.05 | 0.21 | -0.49 | -1.15 | 0.001 | 0.12 | 0.04 | no |

**Table 2. What each strategy did (0.2% round-trip cost).**

| asset | model | delta | total return | max drawdown | trades/yr | time in market | hit rate |
|---|---|---|---|---|---|---|---|
| BTC | logistic | 0.00 | -94% | -98% | 338 | 68% | 52.9% |
| BTC | logistic | 0.05 | -14% | -62% | 118 | 8% | 52.9% |
| BTC | boosting | 0.00 | -93% | -98% | 452 | 53% | 54.2% |
| BTC | boosting | 0.05 | -92% | -97% | 385 | 27% | 54.2% |
| BTC | MLP | 0.00 | -91% | -97% | 437 | 56% | 53.4% |
| BTC | MLP | 0.05 | -72% | -90% | 360 | 28% | 53.4% |
| ETH | logistic | 0.00 | -93% | -99% | 365 | 52% | 52.4% |
| ETH | logistic | 0.05 | +83% | -45% | 121 | 8% | 52.4% |
| ETH | boosting | 0.00 | -95% | -99% | 409 | 49% | 53.3% |
| ETH | boosting | 0.05 | -58% | -88% | 268 | 19% | 53.3% |
| ETH | MLP | 0.00 | -68% | -97% | 407 | 50% | 53.6% |
| ETH | MLP | 0.05 | -3% | -85% | 283 | 22% | 53.6% |

Net Sharpe was positive for 4 of the 12 strategies (BTC logistic regression at delta
0.05, ETH logistic regression at delta 0.05, and ETH MLP at both deltas), and each
of those is below buy-and-hold over the full period. Strategies made between 118
and 452 round trips a year, so at 0.2% each they paid roughly 24% to 90% of the
position's value in costs every year.

### 5.2 Baselines

**Table 3. Baselines at the primary cost, out of sample.**

| asset | rule | total return | Sharpe | max drawdown |
|---|---|---|---|---|
| BTC | buy-and-hold | +727.2% | 0.81 | -77.1% |
| BTC | cash | 0.0% | 0.00 | 0.0% |
| BTC | Kestrel rule | -40.9% | -0.53 | -53.9% |
| ETH | buy-and-hold | +1,181.3% | 0.87 | -81.2% |
| ETH | cash | 0.0% | 0.00 | 0.0% |
| ETH | Kestrel rule | +16.5% | 0.22 | -36.1% |

Buy-and-hold's Sharpe for ETH is 0.87 in Table 3, but 0.86 on the bars used to
score the strategies. The difference is one bar. The bar opening at 20:00 UTC on
2020-04-25 has zero volume in both files, so its volume feature is undefined, no
model made a prediction, and the strategy comparison leaves it out. The baseline
table keeps it, as do the cost sensitivity and regime results.

The Kestrel rule runs on hourly candles with bounded indicator windows, so it is
context, not a like-for-like comparator. It made about 35 to 37 trades a year,
lost money on BTC and made a small gain on ETH, far below holding in both cases.

### 5.3 Cost sensitivity, break-even cost and uncertainty

**Table 4. Sharpe ratio at three round-trip costs, the cost at which net Sharpe
reaches zero, and the bootstrap 95% interval for the Sharpe difference against
buy-and-hold at 0.2%.**

| asset | model | delta | Sharpe at 0.1% | at 0.2% | at 0.4% | break-even cost | 95% interval |
|---|---|---|---|---|---|---|---|
| BTC | logistic | 0.00 | 0.10 | -0.59 | -1.97 | 0.115% | [-1.87, -0.94] |
| BTC | logistic | 0.05 | 0.49 | 0.06 | -0.81 | 0.213% | [-1.51, -0.03] |
| BTC | boosting | 0.00 | 0.37 | -0.65 | -2.67 | 0.136% | [-2.09, -0.88] |
| BTC | boosting | 0.05 | 0.26 | -0.88 | -3.12 | 0.123% | [-2.42, -0.97] |
| BTC | MLP | 0.00 | 0.42 | -0.55 | -2.47 | 0.143% | [-1.88, -0.85] |
| BTC | MLP | 0.05 | 0.70 | -0.37 | -2.50 | 0.165% | [-1.90, -0.47] |
| ETH | logistic | 0.00 | 0.26 | -0.36 | -1.59 | 0.142% | [-1.75, -0.69] |
| ETH | logistic | 0.05 | 0.78 | 0.43 | -0.28 | 0.322% | [-1.23, 0.38] |
| ETH | boosting | 0.00 | 0.24 | -0.47 | -1.90 | 0.134% | [-1.88, -0.82] |
| ETH | boosting | 0.05 | 0.56 | -0.12 | -1.48 | 0.183% | [-1.74, -0.25] |
| ETH | MLP | 0.00 | 0.71 | 0.01 | -1.40 | 0.201% | [-1.44, -0.32] |
| ETH | MLP | 0.05 | 0.86 | 0.21 | -1.10 | 0.232% | [-1.38, 0.07] |

At 0.1% every strategy has a positive net Sharpe; at 0.4% none does. Ten of the 12
bootstrap intervals lie entirely below zero. The two that include zero are ETH
logistic regression and ETH MLP, both with delta 0.05.

### 5.4 Regime split (pre-registered as report-only)

Bars are labelled by BTC's trailing 90-day return: above +20% is bull, below -20%
is bear, anything else is sideways. The same labels are used for ETH. The split is
not part of the pass bar. It describes the sample and tests nothing.

**Table 5. Net Sharpe, with net total return in brackets, by regime at 0.2%.**

| asset | model | delta | bull (5,534 bars) | bear (2,568) | sideways (7,053) |
|---|---|---|---|---|---|
| BTC | logistic | 0.00 | 0.25 (-1%) | -0.21 (-28%) | -1.60 (-92%) |
| BTC | logistic | 0.05 | 1.11 (+106%) | 0.35 (+8%) | -1.20 (-61%) |
| BTC | boosting | 0.00 | 0.15 (-8%) | 0.17 (-7%) | -1.87 (-92%) |
| BTC | boosting | 0.05 | -0.23 (-30%) | 0.29 (+4%) | -2.23 (-88%) |
| BTC | MLP | 0.00 | -0.05 (-28%) | -0.03 (-18%) | -1.28 (-85%) |
| BTC | MLP | 0.05 | 0.43 (+26%) | 0.42 (+11%) | -1.61 (-80%) |
| ETH | logistic | 0.00 | 0.60 (+58%) | -0.16 (-36%) | -1.39 (-93%) |
| ETH | logistic | 0.05 | 1.31 (+183%) | 0.97 (+49%) | -0.79 (-57%) |
| ETH | boosting | 0.00 | 0.38 (+15%) | 0.06 (-25%) | -1.56 (-94%) |
| ETH | boosting | 0.05 | 0.28 (+8%) | 0.71 (+32%) | -1.01 (-70%) |
| ETH | MLP | 0.00 | 0.90 (+141%) | 0.32 (-6%) | -0.98 (-86%) |
| ETH | MLP | 0.05 | 0.86 (+106%) | 0.31 (+1%) | -0.51 (-53%) |

All 12 strategies have a negative Sharpe in the sideways regime, the largest of the
three by bar count. Ten of 12 are positive in the bull regime. A small positive
Sharpe can sit beside a negative total return, because compounding penalises
volatility and the Sharpe ratio uses the simple mean.

### 5.5 Hypotheses

- **H1 (no model beats buy-and-hold by the margin in both halves): supported.** No
  strategy cleared the margin in either half, let alone both.
- **H2 (accuracy above 50% but small, with an edge smaller than the cost): partly
  supported.** Hit rates run from 52.4% to 54.2%. The break-even cost is below 0.2%
  for 8 of 12 strategies and above it for 4 (BTC logistic regression at delta 0.05,
  ETH logistic regression at delta 0.05, and ETH MLP at both deltas). Those 4 still
  trail buy-and-hold.
- **H3 (the complex models do not beat logistic regression): mixed.** Each complex
  model has four comparisons with logistic regression at the same asset and delta.
  Gradient boosting lost all four. The MLP won both at delta 0 (BTC -0.55 against
  -0.59, ETH 0.01 against -0.36) and lost both at delta 0.05. The best net Sharpe
  of all 12 belongs to logistic regression (ETH, delta 0.05, 0.43). We did not test
  whether these differences are statistically significant.

### 5.6 Exploratory observations

These were not pre-registered and should not be read as findings.

- **The hit rates need a stricter benchmark than 50%.** Prices rose in 51.2% of
  out-of-sample BTC bars and 51.3% of ETH bars, so always predicting "up" would
  score that well. Against that benchmark the models' advantage is 1.1 to 3.0
  percentage points. This check was added on 2026-12-18, after the run, from the
  frozen data.
- Net Sharpe was positive in the first half for 11 of 12 strategies and in the
  second half for 1 of 12. Buy-and-hold's Sharpe also fell between the halves (BTC
  0.94 to 0.66, ETH 1.31 to 0.24), so this cannot be read as a clean decay in model
  skill.
- At a 0.1% cost the best strategy (ETH MLP, delta 0.05) has a full-period Sharpe
  of 0.86, level with buy-and-hold to two decimals.
- All nine strategies that beat the random-timing null have p-values of 0.002 or
  less, so they would also survive a Bonferroni correction for 12 tests (0.0042).

## 6. Discussion

**A small timing edge exists, and costs use up most of it.** Nine of 12 strategies
beat a null that shares their time in the market and their trade count, so the
models carry some information about the next 4 hours. Beating that null is not the
same as making money: because the shifted copies pay the same costs, the test
measures timing skill, not profitability. Five of the nine have a negative net
Sharpe. The edge is about the size of the cost, positive everywhere at 0.1% and
nowhere at 0.4%. A trader with cheaper execution could see a better picture, but
the study also leaves out slippage, which works the other way.

**Trading less helped more than modelling more.** Gradient boosting never beat
logistic regression at the same asset and delta, and the MLP did so only at delta 0.
Raising delta to 0.05 cut logistic regression's trading by about two thirds and
improved its net Sharpe by 0.65 on BTC and 0.78 on ETH, the two largest gains from
the threshold. The pattern has an exception: gradient boosting on BTC got worse
with the higher threshold. Bysik and Ślepaczuk (2026) reach a similar view on hourly
data, where filtering out weak forecasts mattered more than the choice of model.

**Buy-and-hold was a hard bar in this sample.** Both assets rose strongly from 2020
to 2026 (+727% and +1,181%), so a strategy that spends time in cash gives up return
and has to earn it back through lower volatility. The pass bar was also strict by
design, asking for a margin in both halves, a timing null and a multiple-testing
correction at once. A model could miss it and still interest someone who cannot
tolerate buy-and-hold's drawdowns of 77% to 81%. These strategies make a weak case
even there: 10 of the 12 had drawdowns deeper than buy-and-hold on the same asset.

**What this result does not say.** It does not show that machine learning cannot
predict crypto prices. It shows that with these models and features, on two assets
at one exchange, with long or flat positions and a 0.2% round-trip cost, no strategy
cleared a bar fixed in advance.

## 7. Limitations

**Scope.** The study covers two assets that tend to move together, one exchange, one
quote currency, and long or flat positions only. Both halves include large trending
moves, and a flat or falling decade could behave differently.

**Execution.** Trades fill at the bar close with no slippage or latency, which is
optimistic.

**Prior knowledge.** The author had already looked at BTC data from 2021 to 2026 and
knew the broad path of both assets. Pre-registration guards against tuning models to
the test data. It does not make the test blind to what the author already knew.

**Timestamps.** The order of events rests on git commit dates in the author's own
repository, not on an independent registry.

**Thresholds.** The 0.10 margin and the 0.95 Deflated Sharpe probability are
conventions fixed in advance, not derived values. The Sharpe ratio assumes a zero
risk-free rate.

**Model fitting.** 67 of the 504 MLP fits stopped at the 300-iteration cap before
converging. The cap was fixed in advance, so a better-converged network might do
differently. Predictions are averaged over five seeds, but the spread across seeds
was not recorded, so we cannot say how much the results depend on them.

**Regimes and baseline.** Regime labels come from BTC's return for both assets. The
Kestrel baseline trades at an hourly cadence and uses indicator windows bounded to
the last 1,000 hourly and 300 four-hour candles.

## 8. Conclusion

We fixed a protocol, ran it once and reported all 12 strategies. None beat
buy-and-hold by the required margin in either half of a seven-year out-of-sample
period. The models did time the market better than chance, but by an amount that a
0.2% round-trip cost mostly consumed, and added model complexity did not reliably
improve on logistic regression. For a long-or-cash saver choosing among these
options, the sample gives no reason to prefer the models to holding.

## 9. Statements

**Use of AI.** Claude, an AI model made by Anthropic, proposed the default design
choices in the pre-registration, wrote and tested the code, and drafted and edited
the text of this paper.

**Author's statement.** I started this project because my Kestrel bot's trading rule
lost to simply holding Bitcoin in a backtest, and I wanted to know whether
machine-learning models could do better at short-term trading once costs are
counted. I chose the topic, chose to use Bitcoin and Ethereum, and decided to
publish the result even if the models failed.

Claude suggested the default settings for the test. I read them before they were
committed and kept them, including the 0.2% round-trip cost, which I had used in
earlier backtests.

To check the work, I read the test code that blocks future data from leaking into
training, and I recomputed one result by hand in a spreadsheet. I did not review
the statistical formulas line by line, and I did not check Bitstamp's data against
a second source.

I take responsibility for the content of this paper, including any errors.

**Data availability.** The raw Bitstamp files are not redistributed. The repository
contains the script that downloads them and the SHA-256 hashes of the frozen copies.
If Bitstamp revises its history, a new download may not match those hashes.

**Code availability.** The protocol, code, tests and results are in the project
repository, https://github.com/jacopomiazarromeo-code/kestrel, at the commits listed
in section 4. The results tables are produced by `python scripts/run_ml_study.py`.

## References

- Alessandretti, L., ElBahrawy, A., Aiello, L. M. and Baronchelli, A. (2018).
  Anticipating Cryptocurrency Prices Using Machine Learning. *Complexity*, 2018,
  8983590. https://doi.org/10.1155/2018/8983590
- Bailey, D. H., Borwein, J. M., López de Prado, M. and Zhu, Q. J. (2016). The
  Probability of Backtest Overfitting. *Journal of Computational Finance*.
  https://doi.org/10.21314/JCF.2016.322
- Bailey, D. H. and López de Prado, M. (2014). The Deflated Sharpe Ratio:
  Correcting for Selection Bias, Backtest Overfitting, and Non-Normality. *Journal
  of Portfolio Management*, 40(5), 94-107.
  https://doi.org/10.3905/jpm.2014.40.5.094
- Bysik, A. and Ślepaczuk, R. (2026). Machine Learning-Based Bitcoin Trading Under
  Transaction Costs: Evidence From Walk-Forward Forecasting. Preprint,
  arXiv:2606.00060.
- Fischer, T. and Krauss, C. (2018). Deep learning with long short-term memory
  networks for financial market predictions. *European Journal of Operational
  Research*, 270(2), 654-669. https://doi.org/10.1016/j.ejor.2017.11.054
- Gu, S., Kelly, B. and Xiu, D. (2020). Empirical Asset Pricing via Machine
  Learning. *Review of Financial Studies*, 33(5), 2223-2273.
  https://doi.org/10.1093/rfs/hhaa009
- Harvey, C. R., Liu, Y. and Zhu, H. (2016). … and the Cross-Section of Expected
  Returns. *Review of Financial Studies*, 29(1), 5-68.
  https://doi.org/10.1093/rfs/hhv059
- López de Prado, M. (2018). *Advances in Financial Machine Learning*. Wiley.
- Sebastião, H. and Godinho, P. (2021). Forecasting and trading cryptocurrencies
  with machine learning under changing market conditions. *Financial Innovation*,
  7, 3. https://doi.org/10.1186/s40854-020-00217-x
