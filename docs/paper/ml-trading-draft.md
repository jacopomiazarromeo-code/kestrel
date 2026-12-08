# Do machine-learning decision models beat simple rules for short-horizon crypto trading? A pre-registered, cost-aware test

**DRAFT.** Drafted 2026-12-01; Results, Discussion and the abstract's result
sentences added 2026-12-08 from the single committed run. Citations are not yet
verified and the authorship statement is still to be written by the author. The
design is in `preregistration-ml.md`, committed before any model was fitted.

## Abstract

Many papers report that machine-learning models can predict short-term price
moves. Fewer report how many models were tried, what trading costs were charged,
or whether the result held in the second half of the data. We test three
decision models (logistic regression, gradient-boosted trees, a small neural
network) on 4-hour Bitcoin and Ethereum bars from 2018 to 2026, using
walk-forward evaluation, a 0.2% round-trip cost, and a pass bar fixed before the
run: beat buy-and-hold on Sharpe ratio by 0.10 in both halves of the
out-of-sample period, beat a random-timing null, and survive a Deflated Sharpe
correction for the number of trials. None of the 12 strategies passed: every one trailed
buy-and-hold on Sharpe ratio in both halves. Nine of the 12 beat the random-timing
null, so the models carry a small timing signal (hit rates of 52% to 54%), but the
round-trip cost at which each strategy's net Sharpe reaches zero ranged from
0.115% to 0.322%, around the 0.2% charged. The more complex models did not beat
logistic regression consistently.

## 1. Introduction

A trading rule can look good for three different reasons: it found something
real, it was tuned to the past, or it was one of many tried and the best one was
reported. Only the first is useful. Machine-learning models make the second and
third easy, because they have many knobs and are cheap to rerun.

This paper is a controlled test of one narrow question: for a saver who can only
be long or in cash, do ML models add value over simple rules at a 4-hour
horizon, after costs? We do not search for a profitable strategy. We fix the
models, features, costs, test period and pass bar in advance, report every model
tried, and let the result be a failure if that is what the data say.

The question comes from a practical failure. The author built a notification
bot, Kestrel, that watches Bitcoin and Ethereum using a rule of two moving
averages with a trend filter. It never trades. In a backtest on Bitstamp data
it lost to simply holding (about -35% against +146% on BTC, 2021 to 2026). That
backtest harness was not committed and cannot be rerun today, so the number is
used here only as motivation, not as evidence. The lesson that carried over is
procedural: write the rules down before looking at results.

**Contributions.** (1) A fully specified, timestamped protocol for evaluating
short-horizon ML trading models. (2) A complete table of every strategy tried.
(3) A direct comparison of simple and complex models under the same costs and
test. (4) Open code and frozen-data hashes so every number can be regenerated.

## 2. Related work

*Status of these citations: I confirmed title, authors, venue and year from
search records on 2026-12-01. I have not read the full texts. Open each source
and check every claim before it goes in the final paper.*

**Multiple testing and backtest overfitting.** Bailey and López de Prado
propose the Deflated Sharpe Ratio, which adjusts a Sharpe ratio for the number
of strategies tried and for non-normal returns (*Journal of Portfolio
Management*, 2014). Bailey, Borwein, López de Prado and Zhu estimate the
probability of backtest overfitting with combinatorial cross-validation
(*Journal of Computational Finance*, 2016). Harvey, Liu and Zhu argue that the
many factors tested in the equity literature call for a higher significance
threshold, around a t-ratio of 3 (*Review of Financial Studies*, 2016). We use
the first as our main correction and take the other two as the reason for it.

**Validation in finance.** López de Prado's *Advances in Financial Machine
Learning* (Wiley, 2018) argues that ordinary cross-validation leaks information
in financial time series and proposes purging and embargoing. We use
walk-forward evaluation with an embargo, which matches how a live system runs.

**ML for return prediction.** Gu, Kelly and Xiu compare ML methods on monthly US
stock returns and find that trees and neural networks gain from nonlinear
interactions (*Review of Financial Studies*, 2020). Fischer and Krauss apply
LSTM networks to daily S&P 500 constituents and report that they beat memory-free
classifiers (*European Journal of Operational Research*, 2018). Both study equity
cross-sections at daily to monthly horizons, not 4-hour crypto bars, so neither
settles our question.

**ML for crypto.** Sebastião and Godinho study Bitcoin, Ethereum and Litecoin
with several ML models and report that trading strategies built on them can be
profitable after costs (*Financial Innovation*, 2021). Bysik and Ślepaczuk (arXiv:2606.00060, 2026) test XGBoost,
LSTM and iTransformer on about 70,000 hourly BTC observations in a 27-fold
walk-forward protocol; their abstract says sign-based strategies lose money at a
10 basis-point cost and that a cost-aware execution filter restores profits in
selected configurations. **[Abstract only, full text not yet read.]**
Alessandretti, ElBahrawy, Aiello and Baronchelli test ML for anticipating
cryptocurrency prices on daily data from 2015 to 2018 and report that ML-based
trading strategies beat standard benchmarks (*Complexity*, 2018). **[Abstract
only, full text not yet read.]** This literature mixes positive results with weak or
cost-sensitive ones, and often differs in cost treatment and number of trials
reported.

**Gap we address, stated narrowly.** We do not claim that nobody has tested ML on
crypto. We claim a specific protocol: a pre-registered pass bar that requires
both halves of the out-of-sample period, a random-timing null, and a trial
count reported in full, applied to simple and complex models side by side.

## 3. Data

Hourly OHLCV bars for BTC/USD and ETH/USD from Bitstamp, aggregated to 4-hour
bars, 2018-01-01 to 2026-11-30 (last complete month). ETH/USD hourly data begin
on 2018-01-01; BTC/USD before 2014 is mostly zero-volume bars, so both assets
share the 2018 start. Raw files are frozen and their SHA-256 hashes are in the
data manifest (commit `873c4c36fd9a524a0d12b4ad4bf07d16dafb8645`, 2026-12-04):

- `BTCUSD_1h.json`: `7d066e8e4bb970c2352bab719a3bcc119b647db66548a675b5f73ac98921a66c`
- `ETHUSD_1h.json`: `d53b8cd179fafa774bd759dc4b43372327194d8d6bedbad9b6cda7f186933dba`

Each file has 78,144 hourly rows. Ten BTC hours and 15 ETH hours have zero volume
and were kept.

## 4. Methods

**Task.** At each 4-hour close, choose long or flat for the next 4 hours.
Label: 1 if the next return is positive. Position: long if predicted probability
exceeds 0.5 + delta, with delta 0 or 0.05.

**Features.** Lagged returns, volatility, RSI, EMA distances and volume change,
all computed from past data only (full list in the pre-registration).

**Models.** Logistic regression, gradient-boosted trees, and a small MLP, each
with a small fixed hyperparameter grid chosen on a validation slice of the
training window.

**Walk-forward.** Train on 2018-2019, then expand and refit each quarter,
predicting the next quarter. A one-day embargo separates training from test.
The out-of-sample period is 2020-01-01 to 2026-11-30, split into a first half
(to 2023-06-30) and a second half (from 2023-07-01). The pre-registration calls
these H1 and H2, which clashes with the hypothesis names, so the paper uses
"first half" and "second half".

**Costs.** 0.2% round trip charged on the amount traded at each position
change; sensitivity at 0.1% and 0.4%.

**Baselines.** Buy-and-hold, cash, Kestrel's shipped rule, and a random-timing
null made by circularly shifting each model's own positions 1,000 times.

**Pass bar.** A model passes only if, at 0.2% cost, (i) its Sharpe beats
buy-and-hold by at least 0.10 in the first and the second half, (ii) its random-timing p-value is
below 0.05, and (iii) its Deflated Sharpe probability is at least 0.95 with
N = 12 trials.

**Uncertainty.** Block bootstrap (7-day blocks, 2,000 resamples) for the Sharpe
difference against buy-and-hold.

**Pre-registration.** The protocol was committed before any model was fitted;
it is commit `0d64c933d1b173e50934b23ed7f0faaa7535775a` (2026-12-01). The code
and Amendment 1 followed in `849c29497f65191fc49136fca79ed318aa06dfdc`
(2026-12-02), the data freeze in `873c4c36fd9a524a0d12b4ad4bf07d16dafb8645`
(2026-12-04), and the results of the single run in
`29bb4b2a5bf674b91d5fbaecc2d2434b387027c1` (2026-12-08, run on 2026-12-07).

## 5. Results

The study was run once, on 2026-12-07, with the code at commit `849c294` and the
data frozen at commit `873c4c3`. The output is committed unchanged as `29bb4b2`
(`results/ml/results.md` and `results.json`). Nothing was retuned, added or
dropped after the run. Each asset has 15,154 out-of-sample 4-hour bars
(2020-01-01 to 2026-11-30). "Margin" is a strategy's Sharpe ratio minus
buy-and-hold's over the same half; the pass bar needs +0.10 in both halves. The
two halves are called the first half (to 2023-06-30) and the second half
(from 2023-07-01) so they are not confused with hypotheses H1 to H3.

### 5.1 Pass bar

**None of the 12 strategies passed.** Two of the three criteria were not close.

- *Beat buy-and-hold by 0.10 in both halves.* Failed by all 12, in both halves.
  All 24 margins are negative. The closest is ETH logistic with delta 0.05 in the
  second half (margin -0.08); in the first half the same strategy sits at -0.71.
- *Beat the random-timing null (p < 0.05).* Passed by 9 of 12. The three that
  failed are all delta 0: BTC logistic (p = 0.286), ETH logistic (0.125) and ETH
  gradient boosting (0.052). Seven of the nine sit at the smallest p-value the
  1,000 shifts can give, 1/1001.
- *Deflated Sharpe probability of at least 0.95.* Failed by all 12. The highest is
  0.28 (ETH logistic, delta 0.05); under the stricter trial count it is 0.13.

**Table 1. The 12 strategies against the pass bar (0.2% round-trip cost).**

| asset | model | delta | net Sharpe | margin 1st half | margin 2nd half | null p | DSR | DSR strict | passed |
|---|---|---|---|---|---|---|---|---|---|
| BTC/USD | logistic | 0.00 | -0.59 | -1.02 | -2.11 | 0.286 | 0.00 | 0.00 | no |
| BTC/USD | logistic | 0.05 | 0.06 | -0.71 | -1.01 | 0.002 | 0.06 | 0.02 | no |
| BTC/USD | gbt | 0.00 | -0.65 | -0.88 | -2.50 | 0.001 | 0.00 | 0.00 | no |
| BTC/USD | gbt | 0.05 | -0.88 | -0.84 | -3.42 | 0.001 | 0.00 | 0.00 | no |
| BTC/USD | mlp | 0.00 | -0.55 | -0.83 | -2.26 | 0.001 | 0.00 | 0.00 | no |
| BTC/USD | mlp | 0.05 | -0.37 | -0.42 | -2.69 | 0.001 | 0.00 | 0.00 | no |
| ETH/USD | logistic | 0.00 | -0.36 | -0.89 | -1.82 | 0.125 | 0.00 | 0.00 | no |
| ETH/USD | logistic | 0.05 | 0.43 | -0.71 | -0.08 | 0.002 | 0.28 | 0.13 | no |
| ETH/USD | gbt | 0.00 | -0.47 | -0.96 | -1.99 | 0.052 | 0.00 | 0.00 | no |
| ETH/USD | gbt | 0.05 | -0.12 | -0.45 | -1.98 | 0.001 | 0.02 | 0.00 | no |
| ETH/USD | mlp | 0.00 | 0.01 | -0.46 | -1.53 | 0.001 | 0.05 | 0.01 | no |
| ETH/USD | mlp | 0.05 | 0.21 | -0.49 | -1.15 | 0.001 | 0.12 | 0.04 | no |

**Table 2. What each strategy did.**

| asset | model | delta | total return | max drawdown | trades/yr | in market | hit rate |
|---|---|---|---|---|---|---|---|
| BTC/USD | logistic | 0.00 | -94% | -98% | 338 | 68% | 52.9% |
| BTC/USD | logistic | 0.05 | -14% | -62% | 118 | 8% | 52.9% |
| BTC/USD | gbt | 0.00 | -93% | -98% | 452 | 53% | 54.2% |
| BTC/USD | gbt | 0.05 | -92% | -97% | 385 | 27% | 54.2% |
| BTC/USD | mlp | 0.00 | -91% | -97% | 437 | 56% | 53.4% |
| BTC/USD | mlp | 0.05 | -72% | -90% | 360 | 28% | 53.4% |
| ETH/USD | logistic | 0.00 | -93% | -99% | 365 | 52% | 52.4% |
| ETH/USD | logistic | 0.05 | +83% | -45% | 121 | 8% | 52.4% |
| ETH/USD | gbt | 0.00 | -95% | -99% | 409 | 49% | 53.3% |
| ETH/USD | gbt | 0.05 | -58% | -88% | 268 | 19% | 53.3% |
| ETH/USD | mlp | 0.00 | -68% | -97% | 407 | 50% | 53.6% |
| ETH/USD | mlp | 0.05 | -3% | -85% | 283 | 22% | 53.6% |

Net Sharpe was positive for 4 of the 12 strategies (BTC logistic 0.05, ETH
logistic 0.05, ETH MLP at both deltas), and every one of them is below
buy-and-hold over the full period. Total returns are compared with +727% (BTC)
and +1,181% (ETH) for buy-and-hold in Table 3. Strategies traded between 118 and
452 times a year; the Kestrel rule trades about 35 to 37 times a year.

### 5.2 Baselines

**Table 3. Baselines at the primary cost, out of sample.**

| asset | rule | total return | Sharpe | max drawdown |
|---|---|---|---|---|
| BTC/USD | buy and hold | +727.2% | 0.81 | -77.1% |
| BTC/USD | cash | +0.0% | 0.00 | 0.0% |
| BTC/USD | kestrel rule | -40.9% | -0.53 | -53.9% |
| ETH/USD | buy and hold | +1181.3% | 0.87 | -81.2% |
| ETH/USD | cash | +0.0% | 0.00 | 0.0% |
| ETH/USD | kestrel rule | +16.5% | 0.22 | -36.1% |

Buy-and-hold's Sharpe for ETH is 0.86 in Tables 1 and 2 and 0.87 here. The
strategy rows only count bars on which a model made a prediction (the code masks
out bars without one), and the baseline row is computed on its own set of bars.
I have not checked which bars differ. The Kestrel rule runs on hourly
candles with bounded indicator windows, so it is context, not a like-for-like
comparator. It lost money on BTC and made a small gain on ETH, both far below
holding.

### 5.3 Cost sensitivity, break-even cost and uncertainty

**Table 4. Sharpe ratio at three costs, the cost at which net Sharpe reaches
zero, and a block-bootstrap interval for the Sharpe difference against
buy-and-hold (7-day blocks, 2,000 resamples) at 0.2%.**

| asset | model | delta | Sharpe at 0.1% | at 0.2% | at 0.4% | break-even cost | 95% CI, Sharpe minus buy-and-hold |
|---|---|---|---|---|---|---|---|
| BTC/USD | logistic | 0.00 | 0.10 | -0.59 | -1.97 | 0.115% | [-1.87, -0.94] |
| BTC/USD | logistic | 0.05 | 0.49 | 0.06 | -0.81 | 0.213% | [-1.51, -0.03] |
| BTC/USD | gbt | 0.00 | 0.37 | -0.65 | -2.67 | 0.136% | [-2.09, -0.88] |
| BTC/USD | gbt | 0.05 | 0.26 | -0.88 | -3.12 | 0.123% | [-2.42, -0.97] |
| BTC/USD | mlp | 0.00 | 0.42 | -0.55 | -2.47 | 0.143% | [-1.88, -0.85] |
| BTC/USD | mlp | 0.05 | 0.70 | -0.37 | -2.50 | 0.165% | [-1.90, -0.47] |
| ETH/USD | logistic | 0.00 | 0.26 | -0.36 | -1.59 | 0.142% | [-1.75, -0.69] |
| ETH/USD | logistic | 0.05 | 0.78 | 0.43 | -0.28 | 0.322% | [-1.23, +0.38] |
| ETH/USD | gbt | 0.00 | 0.24 | -0.47 | -1.90 | 0.134% | [-1.88, -0.82] |
| ETH/USD | gbt | 0.05 | 0.56 | -0.12 | -1.48 | 0.183% | [-1.74, -0.25] |
| ETH/USD | mlp | 0.00 | 0.71 | 0.01 | -1.40 | 0.201% | [-1.44, -0.32] |
| ETH/USD | mlp | 0.05 | 0.86 | 0.21 | -1.10 | 0.232% | [-1.38, +0.07] |

Break-even round-trip costs run from 0.115% to 0.322%, around the 0.2% charged.
At 0.1% every strategy has a positive net Sharpe; at 0.4% none does. Ten of the
12 bootstrap intervals lie entirely below zero. The two that include zero are
ETH logistic with delta 0.05 and ETH MLP with delta 0.05, and both have negative
point estimates.

### 5.4 Regime split (pre-registered as report-only)

Bars are labelled by BTC's trailing 90-day return (above +20% bull, below -20%
bear, otherwise sideways). The same labels are used for ETH. This table reports
net Sharpe by regime. It is not part of the pass bar and the labels overlap in
time, so it describes the sample; it does not test anything.

**Table 5. Net Sharpe by regime at 0.2%.**

| asset | model | delta | bull (5,534 bars) | bear (2,568) | sideways (7,053) |
|---|---|---|---|---|---|
| BTC/USD | logistic | 0.00 | +0.25 | -0.21 | -1.60 |
| BTC/USD | logistic | 0.05 | +1.11 | +0.35 | -1.20 |
| BTC/USD | gbt | 0.00 | +0.15 | +0.17 | -1.87 |
| BTC/USD | gbt | 0.05 | -0.23 | +0.29 | -2.23 |
| BTC/USD | mlp | 0.00 | -0.05 | -0.03 | -1.28 |
| BTC/USD | mlp | 0.05 | +0.43 | +0.42 | -1.61 |
| ETH/USD | logistic | 0.00 | +0.60 | -0.16 | -1.39 |
| ETH/USD | logistic | 0.05 | +1.31 | +0.97 | -0.79 |
| ETH/USD | gbt | 0.00 | +0.38 | +0.06 | -1.56 |
| ETH/USD | gbt | 0.05 | +0.28 | +0.71 | -1.01 |
| ETH/USD | mlp | 0.00 | +0.90 | +0.32 | -0.98 |
| ETH/USD | mlp | 0.05 | +0.86 | +0.31 | -0.51 |

All 12 strategies have a negative Sharpe in the sideways regime, which is the
largest of the three by bar count. 10 of 12 are positive in the bull regime.

### 5.5 Hypotheses

- **H1 (no model beats buy-and-hold by the margin in both halves): supported.**
  No model cleared the margin in either half, let alone both.
- **H2 (before costs, accuracy is above 50% but small, and the edge is smaller
  than the round-trip cost): partly supported.** Hit rates run from 52.4% to
  54.2%, above 50% and small. Whether that edge is below the cost depends on the
  strategy: the break-even cost is under 0.2% for 8 of 12 and over it for 4 (BTC
  logistic 0.05, ETH logistic 0.05, ETH MLP at both deltas). Even those 4 do not
  beat buy-and-hold.
- **H3 (gradient boosting and the neural net do not beat logistic regression):
  mixed, mostly supported.** Compared at the same asset and delta there are 4
  pairs per complex model. Gradient boosting never beat logistic regression.
  The MLP beat it twice, both at delta 0 (BTC -0.55 against -0.59; ETH +0.01
  against -0.36), and lost at delta 0.05 on both assets. The best net Sharpe of
  all 12 belongs to logistic regression (ETH, delta 0.05, 0.43). With one run and
  no repeats across random seeds, the MLP's two wins are not evidence of a gain.

### 5.6 Exploratory observations (not pre-registered, do not treat as findings)

- Net Sharpe was positive in the first half for 11 of 12 strategies and in the
  second half for 1 of 12. Buy-and-hold's Sharpe also fell between the halves
  (BTC 0.94 to 0.66, ETH 1.31 to 0.24), so this is not a clean decay in model
  skill.
- At 0.1% cost the best strategy (ETH MLP, delta 0.05) has a full-period Sharpe
  of 0.86, level with buy-and-hold's 0.86 to two decimals. The pass bar was fixed
  at 0.2% and this slice was not chosen in advance.
- Any comparison between BTC and ETH is exploratory: two assets, one run each.

## 6. Discussion

**A small timing edge exists, and fees mostly erase it.** Direction was called
right 52.4% to 54.2% of the time, and 9 of 12 strategies beat a random-timing
null that holds their time in the market and their trade count fixed. So the
models carry some information about the next 4 hours. But five of those nine have
a negative net Sharpe, because the null shares their costs and so tests timing
skill, not profitability. The edge is about the size of the cost: break-even costs
of 0.115% to 0.322% bracket the 0.2% charged, every strategy is positive at 0.1%
and none at 0.4%. A trader with cheaper execution than 0.2% could see a different
picture. This study did not test that, and it also leaves out slippage.

**The complex models did not win consistently.** Gradient boosting was never
better than logistic regression at the same asset and delta, and the MLP won only
at delta 0. The best net Sharpe came from the simplest model with the
higher threshold. A higher threshold (delta 0.05) cut trading by roughly two
thirds for logistic regression and helped it most, which fits the idea that
turnover, not accuracy, is what costs money here. The extra capacity of gradient
boosting and the MLP did not buy a better edge on features this plain.

**Buy-and-hold was a hard bar in this sample.** Both assets rose strongly over
2020 to 2026 (+727% and +1,181%), so a long/flat strategy that is out of the
market part of the time gives up return and has to make it back in lower
volatility. The pass bar was strict by design: it asks for a Sharpe margin in
both halves, a timing null and a multiple-testing correction at once. A model
could miss it and still be a reasonable risk-reducing tool for someone who cannot
stomach drawdowns of 77% to 81%, the figure for buy-and-hold in Table 3. That is
a different question from the one pre-registered here.

**What this result does not say.** It does not show that machine learning cannot
predict crypto prices. It shows that, for these models and features, on two assets
at one exchange, with long/flat positions and a 0.2% round-trip cost, no
strategy cleared a bar fixed in advance. The three hypotheses were written before
the run, and H1 holds in its strongest form.

## 7. Limitations (known now)

- Two assets, one exchange, one currency pair type, long/flat only.
- Execution at the bar close with no slippage, funding or latency: optimistic.
- Prior knowledge: the author had already looked at BTC data from 2021 to 2026
  and knows the broad path of both assets, so the test is not fully blind to
  the author's expectations. The pre-registration controls model tuning, not
  that.
- Both halves include large, trending moves; a flat or falling decade could
  behave differently.
- Pass thresholds (0.10 margin, 0.95 DSR) are conventions fixed in advance, not
  derived.
- Sharpe assumes zero risk-free rate.
- The MLP hit scikit-learn's iteration cap (300) and raised 67 convergence
  warnings during the walk-forward fits. Its settings were pre-registered and not
  tuned, so a better-converged network might do differently.
- The frozen data contain 10 zero-volume hours for BTC and 15 for ETH. They were
  kept, as pre-registered.
- The Kestrel baseline is replayed at hourly cadence with indicator windows
  bounded to the last 1,000 hourly and 300 4-hour candles, so it is context, not
  a like-for-like comparator.
- One run, one random seed: the MLP in particular could vary across seeds.
- Regime labels come from BTC's return for both assets.

## 8. Statements

**Authorship and AI use.** *[Author to confirm and edit.]* The author chose the
question, reviewed and approved every design choice in the pre-registration, and
verified that all reported numbers regenerate from one command. Claude (an AI
model) drafted the protocol defaults, wrote and tested code, and drafted text.
The author is responsible for the content and can explain the methods.

**Data availability.** Raw Bitstamp files are frozen; SHA-256 hashes are given.
**[Check Bitstamp's terms before redistributing the files; otherwise publish the
fetch script and hashes only.]**

**Code availability.** Pre-registration commit `0d64c93`, code commit `849c294`,
results commit `29bb4b2` (full hashes in section 4). **[Repository link to add
once the repo is public.]**

## 9. References (to verify before submission)

- Bailey, D. H. and López de Prado, M. (2014). The Deflated Sharpe Ratio:
  Correcting for Selection Bias, Backtest Overfitting and Non-Normality.
  *Journal of Portfolio Management* 40(5).
- Bailey, D. H., Borwein, J. M., López de Prado, M. and Zhu, Q. J. (2016). The
  Probability of Backtest Overfitting. *Journal of Computational Finance* 20(4).
- Harvey, C. R., Liu, Y. and Zhu, H. (2016). ...and the Cross-Section of
  Expected Returns. *Review of Financial Studies* 29(1), 5-68.
- Gu, S., Kelly, B. and Xiu, D. (2020). Empirical Asset Pricing via Machine
  Learning. *Review of Financial Studies* 33(5), 2223-2273.
- Fischer, T. and Krauss, C. (2018). Deep learning with long short-term memory
  networks for financial market predictions. *European Journal of Operational
  Research* 270(2), 654-669.
- López de Prado, M. (2018). *Advances in Financial Machine Learning*. Wiley.
- Sebastião, H. and Godinho, P. (2021). Forecasting and trading
  cryptocurrencies with machine learning under changing market conditions.
  *Financial Innovation* 7. [Verify volume and details.]
- Alessandretti, L., ElBahrawy, A., Aiello, L. M. and Baronchelli, A. (2018).
  Anticipating cryptocurrency prices using machine learning. *Complexity*, 2018,
  article 8983590. [Metadata confirmed from the publisher record; read the full
  text before citing claims.]
- Bysik, A. and Ślepaczuk, R. (2026). Machine Learning-Based Bitcoin Trading Under
  Transaction Costs: Evidence From Walk-Forward Forecasting. arXiv:2606.00060.
  [Preprint; metadata confirmed from the arXiv listing, full text not yet read.]
