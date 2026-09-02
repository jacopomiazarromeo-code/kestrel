# Q3, contributions against drift: pre-registration

Written and committed **before** any Q3 result was computed. Data was fetched
and its adjustment verified first; nothing about the question below was decided
by looking at an outcome.

Scope is Q3 alone, from
`docs/superpowers/specs/2026-09-02-savings-allocator-measurement-design.md`.
Q1 and Q2 are not run here.

## The question

A portfolio is set to target weights with a lump sum. Every month a fixed
contribution arrives and is spent entirely on whichever asset is furthest
**below** its target. Nothing is ever sold.

**For how long does that keep the portfolio inside its tolerance band, and at
what contribution size does it stop working?**

This decides the architecture of the bot, which is why it is being measured
first. If contributions alone hold the line, the selling path never executes,
there is no recurring taxable event, and the remaining job is one buy order a
month that a standing order or two minutes by hand already covers. If they do
not, selling is routine, and automation has a real case.

## Data

- **VFINX** (Vanguard 500 Index) and **VBMFX** (Vanguard Total Bond Market
  Index), monthly, dividend-adjusted, from Yahoo Finance.
- Common span **1986-12 to 2026-09**, 478 months, set by VBMFX's start.
- Adjustment verified before use: the adjusted/unadjusted ratio is 0.39 (VFINX)
  and 0.14 (VBMFX) at the start of the sample and exactly 1.00 at the end, which
  is what cumulative dividend reinvestment looks like and what a price-only
  series could not produce.
- Stooq was tried first and rejected: it now serves a JavaScript proof-of-work
  challenge instead of CSV.
- Mutual funds rather than ETFs, because bond ETFs start in 2002-2003 and would
  cut the sample to two stress events. This sample contains 1987, 1990,
  2000-2002, 2008, 2020 and 2022.

## Procedure

1. Start with lump sum `Y` split at the target weights.
2. Each month, in this order: apply that month's returns, add contribution `X`,
   spend all of `X` on the asset furthest below target.
3. Never sell. Record whether `max |actual weight - target weight|` is inside
   the band after the contribution is spent.

Band is **5 percentage points**. Costs are **5 basis points per side**, matching
v3. Contribution `X` is **constant in nominal terms** for the whole sample.

## What is swept, and all of it is reported

- **Target allocations:** 40/60, 60/40 and 80/20 equity/bonds.
- **Contribution ratios `X/Y`:** 0, 0.25%, 0.5%, 1%, 2%, 3% and 5% of the
  *initial* lump sum, per month. `X/Y` at 0 is the control: pure drift, no
  contributions, which is what the correction is measured against.

21 combinations. All 21 reported, including the ones that fail, and no
combination is dropped or added after seeing a result.

## Pre-committed reporting rules

- **Sufficient** means at least **95% of months inside the band**. Chosen now
  rather than after seeing the distribution.
- **The failure date is reported, not just the rate.** For every combination,
  the first month after which the portfolio never returns inside the band. A
  configuration that works for fifteen years and then stops is a different
  finding from one that never works, and a single percentage would hide it.
- **Forced sales per decade** under the alternative policy of selling whenever
  contributions could not restore the band. This is the number the bot's design
  actually turns on, and it is the count of taxable events.
- **The zero-contribution control is reported beside every result.** If a
  contribution ratio does not beat pure drift, the contributions are not doing
  the work and the mechanism is not what it appears to be.

## Expectation

The design spec recorded **no expectation** for Q3 and that stands: the answer
depends on a ratio specific to one person, and I do not know it.

What I will record is a **mechanism prediction**, because it is falsifiable
independently of the answer:

> The corrective power of a fixed contribution decays as the portfolio grows,
> since `X` is constant while `Y` compounds. So if contribution-steering works
> it will work **early and fail late**, and the failure will be a one-way
> transition rather than intermittent.

If instead the result is intermittent — in the band, out, and back in over
decades — the mechanism above is wrong and I will say so rather than
reinterpreting it.

I also expect equity to spend most of the sample as the **overweight** asset,
so nearly every contribution goes to bonds. If that is true, the strategy is
mathematically incapable of correcting an equity overweight by any amount other
than dilution, and its ceiling is set by arithmetic rather than by tuning.

## What this cannot answer

- Nothing about **return**. Q3 measures drift control only. A configuration that
  holds the band perfectly may be a bad portfolio, and this document takes no
  position on which allocation anyone should hold.
- Nothing about **whether rebalancing is worth doing at all**. That is Q2 and it
  is not run here.
- Italian tax is **not modelled**. Only the count of events that would create the
  liability is reported.
- Monthly observations, so intra-month band breaches are invisible. This
  understates breaches, which biases the result **toward** contributions looking
  sufficient. Stated now because it favours the outcome I would find convenient.
- One vendor, one currency, two funds standing in for two asset classes. Nothing
  here extends to international equity, credit or inflation-linked bonds.

Not investment advice, and I am not a licensed adviser. This measures how an
allocation rule behaved on past data.
