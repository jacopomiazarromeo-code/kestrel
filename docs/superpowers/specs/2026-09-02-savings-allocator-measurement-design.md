# Savings allocator: the measurement, not the bot

Written before any code and before any result.

This spec covers **only the measurement**. It does not build the trading bot.
Its entire purpose is to find out whether that bot is worth building, and to
produce the one input the bot cannot supply for itself: an allocation chosen
against measured history rather than a feeling.

## Why this exists

The proposal was a savings bot that makes low-risk decisions with real money at
Interactive Brokers, with a stated tolerance of about -20% drawdown, a lump sum
now and monthly contributions on top.

Three attempts in this repo have already established the structural finding:
`these rules change how much risk you carry, not how much you earn per unit of
it`. A low-risk allocator is the purchasable side of that sentence, so the
instinct is sound. But v3 also established the benchmark that killed the best
of the four equity strategies: the **static-blend null**. Anything that claims
to reduce risk has to beat simply holding less of the index and the rest in
cash, with no rules at all.

A rebalancing bot is subject to that same null, in a sharper form: it has to
beat *setting the weights once and never touching them again*. That is the
question this measurement answers, and until it is answered the bot has no
justification.

## The v3 harness is gone, and that is the first thing to fix

`docs/strategy-v3-results.md` reports 26 years across 18 ETFs. There is no
equity backtest code in this repository, no data dependency in
`requirements.txt` that could fetch it, and nothing matching in `.gitignore`.
The harness was throwaway.

So the v3 numbers cannot currently be reproduced, re-run, or extended. In a
repository that fsyncs its ledger and throws out results that only hold in one
half of a sample, that is the loose thread. The harness built here is committed,
tested, and reusable, and that is a requirement rather than a nicety.

## What is measured

Three questions. Only Q2 is a hypothesis test; being clear about which is which
is the point.

### Q1 - Calibration (descriptive, no null)

Which static stock/bond mixes historically produced roughly a -20% maximum
drawdown, and what did each cost in return?

Output is a table across mixes from 100/0 to 0/100 in 10% steps: total return,
CAGR, volatility, Sharpe, max drawdown, and the loss suffered in each named
crash in the sample. No pass or fail. The reader picks a row.

Measured on a lump sum with **no contributions**. Contributions are themselves a
rebalancing mechanism, so including them here would confound Q2 before it is
asked. Contributions enter the study only in Q3, where they are the subject.

This is deliberately not a recommendation. The software has no licence to hold
an opinion about which row is correct, and neither do I.

### Q2 - Does rebalancing beat not rebalancing? (the hypothesis test)

Four policies, fixed now, **all four reported** whatever comes out:

- **P0 never rebalance.** Set the weights once, let them drift. This is the null.
- **P1 calendar monthly.**
- **P2 calendar annual.**
- **P3 threshold band.** Rebalance only when a weight drifts more than 5
  percentage points from target.

Pre-committed failure conditions. A policy is reported as a **failure** unless
it clears every one:

1. **Beats P0 never-rebalance on Sharpe** over the full period.
2. **Holds up in both halves** of the sample, split at the **calendar**
   midpoint rather than by observation count, matching how v3 reported its
   2000-2013 and 2013-2026 halves. A result present in only one half is not a
   result.
3. **Margin, not a hair.** Four policies are being tested, so a Sharpe edge
   below 0.10 over P0 is a tie, and a tie is a failure. This is v3's condition 4,
   carried over unchanged and for the same reason.
4. **Survives costs.** Measured after per-side costs, with turnover reported
   alongside so cost sensitivity is visible.

### Q3 - Can contributions alone correct the drift? (measurement, no null)

Given a lump sum `Y` and a monthly contribution `X`, steering every contribution
into whichever asset is underweight: what fraction of months stays inside the 5
point band without ever selling, and at what `X/Y` ratio does that stop working?

Output is that fraction as a function of `X/Y`, swept across a range that brackets
the real one, with the ratio at which contribution-steering ceases to be
sufficient stated as a number.

This is the question with the most consequence for the bot and the least prior
art, because the answer depends on a ratio specific to one person rather than on
anything published. It decides whether selling is rare or routine, and selling
is simultaneously the taxable event and the dangerous code path.

## Pre-registered expectation

Recorded now so it cannot be revised afterwards.

**Q2 will find that rebalancing adds approximately nothing in return, and that
its real effect is on risk** - the same structural finding as v1, v2 and v3. If
any policy shows a large return edge, the first assumption is a bug in the
implementation, and the bug will be looked for before the result is believed.

**Q3 is genuinely unknown.** No expectation is recorded because there is none.

A separate `docs/allocation-preregistration.md` is committed before the first
result is computed, following the house pattern set by the v2 and v3
pre-registrations. This section is its source.

## Data

**Universe for the backtest:** long-running dividend-adjusted index mutual funds
rather than ETFs. Bond ETFs start too late - IEF and TLT in 2002, AGG in 2003 -
so an ETF-based stock/bond sample cannot see the dot-com bust at all, leaving
only two stress events and a weak both-halves split. Vanguard's VFINX (equity)
and VBMFX (bonds) extend the sample far enough to cover three crashes.

**Universe for what would actually be traded:** liquid ETFs at IBKR. These are
never conflated. The backtest measures the asset class; the bot would hold the
instrument.

**Adjustments:** dividend-adjusted throughout. v3 recorded why, and it applies
with more force here: over a multi-decade sample of a bond-heavy portfolio,
reinvested income is most of the answer, and price-only closes would flatter any
policy that sits in cash.

**Vendor:** not yet chosen, and choosing it is the **first implementation task**,
before any other module is written. It is settled by fetching the candidate
series and checking three things: that the full history actually arrives, that
the values are dividend-adjusted, and that a 3-month bill series is available
from the same or a documented second source. One vendor, named in the results.
No other module may be written against an assumed vendor.

**Risk-free rate:** Sharpe is an excess-return measure, so it needs one, and
over a sample running from the 1980s the short rate moves from roughly 8% to
roughly zero. Assuming zero would inflate every Sharpe in the early half and
leave the late half untouched - which is precisely the axis the both-halves test
reads, so the assumption would manufacture exactly the kind of split-sample
artefact the test exists to catch. A 3-month Treasury bill series is fetched and
used as the risk-free rate throughout. If no such series proves fetchable, the
fallback is to report Sharpe at a zero risk-free rate **and** state the bias in
the results, never to leave the assumption unstated. v3 did not record this
choice; that gap is closed here.

**Cache:** fetched series are cached on disk. A backtest that silently depends on
a network call is a backtest that cannot be reproduced.

## Architecture

A new `kestrel/allocation/` subpackage. Existing modules are untouched; this
neither depends on nor disturbs `signals.py`, `market.py` or `backtest.py`,
which remain the crypto path.

| Module | Purpose | Depends on |
|---|---|---|
| `prices.py` | Fetch and cache dividend-adjusted daily series. Fetcher injected. | vendor client (injected) |
| `portfolio.py` | The simulation. Pure function: prices, weights, policy, contributions, costs in; equity curve and trade log out. | nothing |
| `policies.py` | P0-P3 as small independent objects with one method. | nothing |
| `metrics.py` | CAGR, volatility, Sharpe, max drawdown, both-halves split, turnover, taxable-sale count. | nothing |
| `report.py` | Renders the result tables in the house style. | metrics |

Entry point `python -m kestrel allocate`, following the existing `__main__.py`
pattern.

**The load-bearing boundary is that `portfolio.simulate` is pure and takes
prices as an argument.** It performs no IO and knows nothing about vendors, so
every test is deterministic against hand-built fixtures where the answer can be
worked out by hand. This mirrors the existing choice to inject the exchange into
`MarketFeed` so tests never touch the network, and it is what makes the
correctness guarantees below testable rather than aspirational.

## Correctness requirements

Each of these is a bug this repository has already been bitten by, or the direct
cause of a result it had to throw away.

- **Returns compound.** The shipped crypto backtest summed arithmetic per-trade
  returns and compared them against a compounded buy-and-hold, and had to be
  fixed. `metrics.py` computes drawdown off the peak of a daily equity curve
  directly. This is deliberately *not* an import of `_compound` in
  `kestrel/backtest.py:34-48`: that function reduces a list of discrete
  per-trade returns, whereas an allocator produces a continuous curve, so the
  input shapes genuinely differ. The arithmetic is the same in form and the same
  correctness property - compounded, measured off the running peak - is
  preserved and separately tested.
- **Costs are charged per side, on every rebalance.** On the live crypto config,
  adding a 0.2% round trip moved BTC from -6.1% to -35.2%. Turnover was the whole
  story once before and a rebalancing study is precisely where it would be again.
- **No lookahead.** Decisions use data up to and including the decision date and
  execute at the next available close. A 4h candle lookahead bug was already
  found and fixed once in this repo.
- **Contributions are explicit and timed**, never smeared across the period. Q3
  is a question about a ratio, so the ratio has to be a parameter rather than an
  assumption.
- **Taxable sales are counted and reported as a first-class metric.** Italian tax
  is not modelled - IBKR is not a sostituto d'imposta for an Italian resident, so
  gains are self-declared, and modelling that reliably is out of scope. Counting
  the events that create the liability is not, and reporting sales per year keeps
  the real cost visible instead of hidden behind a metric that ignores it.

## Testing

The repository has already deleted vacuous assertions twice, so: every test
asserts a computed number, and none asserts that a count is non-negative.

- **Simulation against hand-worked fixtures.** Constant prices produce zero drift
  and zero trades. One asset doubling produces a known drift and a known
  correcting trade, checked against arithmetic done by hand in the test.
- **Costs bite.** On identical prices, a policy that trades more must end with
  strictly less money. This is a property, and it is asserted as one.
- **No lookahead.** Moving a price spike one day later must not change any
  decision taken before it.
- **Both-halves split.** Verified against a fixture whose two halves are
  constructed to disagree, so the split is proven to detect what it exists to
  detect.
- **Cache.** A second fetch performs no network call.

## Out of scope

Named explicitly so scope creep has to be a decision rather than a drift.

- The trading bot, the IBKR integration, order handling, and every question
  about execution safety. Deferred until this measurement says whether there is
  anything worth executing.
- Choosing the allocation. The output is a table; the choice is the reader's.
- Modelling Italian tax. Only the event count that drives it is reported.
- Reproducing the v3 results. Worth doing and not done here.

## Limits

Two funds standing in for two asset classes, so nothing here says anything about
international equity, credit, or inflation-linked bonds. One vendor. Closing
prices, no slippage beyond a flat per-side cost. No tax. The sample contains
three crashes, which is more than the ETF universe allows and still a very small
number of independent stress events - the both-halves test constrains the answer
but cannot rescue it from that.

Above all: a backtest measures how a rule behaved on one realised path of
history. It is weak evidence about the future in either direction, and the
rebalancing question is one where the honest expected effect is small enough
that this sample may simply be unable to resolve it. That outcome - `the sample
cannot tell` - is a permitted and reportable result, and it is not the same as
failure.

Not investment advice, and I am not a licensed adviser. This measures how
allocation rules behaved on past data.
