# Q3, contributions against drift: results

All 21 combinations from `docs/allocation-q3-preregistration.md`, reported as
promised. Nothing was tuned, nothing was added after seeing results, and no
combination was dropped.

**Verdict: all 21 fail.** The pre-committed threshold was 95% of months inside
the band. The best combination reaches 71.9%, and most reach about half that.
**Steering contributions cannot hold a 5-point band.** Selling is necessary.

But the number that matters for the bot is not that one, and it points the
other way. See "What this means for the bot".

## Sample

VFINX and VBMFX, monthly, dividend-adjusted, Yahoo Finance.
**1987-01 to 2026-09, 477 monthly returns, 39.8 years.**

Sanity check before anything was believed:

| | total | CAGR |
|---|---|---|
| VFINX (equity) | +6,794.9% | **11.24%** |
| VBMFX (bonds) | +585.8% | **4.96%** |

Both are right for the period, and the 6.3-point annual gap between them is the
engine of everything below.

## The full grid

Lump sum 100,000. Band 5 points. Cost 5bp per side. Contribution is a fixed
nominal amount, quoted as a monthly percentage of the *initial* lump sum.

| target | X/Y | monthly X | in band | permanent exit | sales | per decade | end equity |
|---|---|---|---|---|---|---|---|
| 40/60 | 0.00% | 0 | 7.1% | 2009-04 | 23 | 5.8 | 87.0% |
| 40/60 | 0.25% | 250 | 33.3% | 2012-12 | 20 | 5.0 | 80.7% |
| 40/60 | 0.50% | 500 | 40.9% | 2013-03 | 19 | 4.8 | 78.4% |
| 40/60 | 1.00% | 1,000 | 48.8% | 2013-07 | 19 | 4.8 | 76.6% |
| 40/60 | 2.00% | 2,000 | 51.4% | 2013-09 | 16 | 4.0 | 75.5% |
| 40/60 | 3.00% | 3,000 | 52.0% | 2013-09 | 17 | 4.3 | 75.2% |
| 40/60 | 5.00% | 5,000 | 53.2% | 2013-09 | 16 | 4.0 | 74.8% |
| 60/40 | 0.00% | 0 | 7.8% | 2009-04 | 26 | 6.5 | 93.8% |
| 60/40 | 0.25% | 250 | 39.2% | 2013-03 | 24 | 6.0 | 89.3% |
| 60/40 | 0.50% | 500 | 48.6% | 2013-10 | 21 | 5.3 | 87.8% |
| 60/40 | 1.00% | 1,000 | 50.9% | 2014-02 | 16 | 4.0 | 86.6% |
| 60/40 | 2.00% | 2,000 | 50.9% | 2016-03 | 17 | 4.3 | 85.9% |
| 60/40 | 3.00% | 3,000 | 53.7% | 2016-03 | 16 | 4.0 | 85.6% |
| 60/40 | 5.00% | 5,000 | 53.7% | 2016-03 | 16 | 4.0 | 85.3% |
| 80/20 | 0.00% | 0 | 22.4% | 2009-07 | 14 | 3.5 | 97.6% |
| 80/20 | 0.25% | 250 | 64.2% | 2016-11 | 10 | 2.5 | 94.8% |
| 80/20 | 0.50% | 500 | 65.4% | 2020-04 | 10 | 2.5 | 94.0% |
| 80/20 | 1.00% | 1,000 | 69.4% | 2020-06 | 10 | 2.5 | 93.3% |
| 80/20 | 2.00% | 2,000 | 71.9% | 2020-11 | 9 | 2.3 | 92.7% |
| 80/20 | 3.00% | 3,000 | 71.9% | 2020-11 | 9 | 2.3 | 92.4% |
| 80/20 | 5.00% | 5,000 | 69.2% | 2020-11 | 9 | 2.3 | 92.2% |

## Contributions do a lot, and then stop

The zero-contribution control is the row to read each block against, and the
mechanism is clearly real: at a 40/60 target, contributions lift time-in-band
from **7.1% to 48.8%** and push the permanent failure out from 2009 to 2013.
Buying the underweight asset works.

It also **saturates almost immediately**. Going from 0.25% to 5.00% a month is
twenty times the money, and it buys twenty percentage points of time-in-band
(33.3% to 53.2%) and nine more months of survival. Past about 1% a month the
curve is flat.

The reason is arithmetic rather than parameter choice. The drift is produced by
a 6.3-point annual return gap **compounding on the entire portfolio**, while the
contribution is a **fixed linear** amount. Compounding beats linear eventually
no matter how large the linear term is, so there is no contribution size that
solves this. You cannot contribute your way out.

## The mechanism prediction was right

The pre-registration predicted that contribution-steering would work early and
fail late, in a one-way transition rather than intermittently. In-band rate by
decade, at 1% a month:

| target | 1987-96 | 1997-2006 | 2007-16 | 2017-26 |
|---|---|---|---|---|
| 40/60 | 98% | 49% | 48% | **0%** |
| 60/40 | 100% | 52% | 50% | **0%** |
| 80/20 | 98% | 87% | 78% | **14%** |

Monotonic decay to near zero in every case. The transition is one-way, as
predicted, and the `permanent exit` column confirms the band is never regained
afterwards.

## The other prediction was wrong, and here is how

The pre-registration also predicted that equity would spend most of the sample
as the overweight asset, so that **nearly every contribution would go to bonds**,
leaving the rule unable to correct an equity overweight except by dilution.

That is **false as stated**. Where the contributions actually went:

| target | to equity | to bonds |
|---|---|---|
| 40/60 @ 1%/mo | 15% | 85% |
| 60/40 @ 1%/mo | 26% | 74% |
| 80/20 @ 1%/mo | 42% | 58% |
| 80/20 @ 5%/mo | 49% | 51% |

The prediction survives roughly at low contribution ratios and collapses at high
ones. The reason is the part I had not thought about: after the dot-com bust
equity was the **underweight** asset for years - 68.7% against an 80% target in
January 2003 - so the rule bought equities into the crash, which is both correct
behaviour and the opposite of what I said would happen.

This mattered. The 92.2% end-equity weight in the 5%/mo row looked wrong on a
back-of-envelope check that assumed all contributions went to bonds, and it was
investigated as a suspected bug before being reported. It was not a bug; the
envelope was.

## What this means for the bot

The headline verdict kills the premise of Q3, but the **forced sales** column
kills the case for the execution engine, which was the actual question.

Across the whole grid, forced sales run at **2.3 to 6.5 per decade** - one
taxable event every eighteen months to four years. At a realistic 1% a month:
**4.0 to 4.8 sales per decade.**

So the honest specification of the proposed IBKR bot is: *a continuously running
service holding credentials that can move real money, whose entire workload is
roughly one trade every two to four years, plus one buy a month.*

That is a very large amount of risk, credential exposure and code for a job that
is a calendar reminder and about ten minutes of work per decade. On this
evidence the execution engine should not be built. The defensible product is the
one Kestrel already is: something that watches and tells you, while you place
the trade.

## What Q3 does not say

**It does not say you should rebalance at all.** Q3 measured how often a 5-point
band breaks, not whether holding the band is worth anything. Whether rebalancing
beats never rebalancing is Q2, it has not been run, and the pre-registered
expectation for it is that it will find nothing in return terms. If Q2 finds
nothing, the correct number of trades is zero and there is nothing to automate
in the first place.

The order was lucky rather than clever: Q3 was the cheap question and it
answered the expensive one.

## Limits

- **The 5-point band is a choice, not a fact**, and every frequency here is
  conditional on it. A wider band breaks far less often. The band was fixed in
  advance to avoid tuning it against the answer, but no claim is made that 5
  points is correct.
- **Monthly observations**, so intra-month breaches are invisible. This
  understates breaches and therefore flatters contribution-steering - it biases
  toward the convenient conclusion, which is why it was stated in advance.
- **Fixed nominal contributions.** A contribution that grew with income would do
  better than shown, though it cannot escape the compounding-versus-linear
  argument, only postpone it.
- Two funds standing in for two asset classes, one vendor, one currency. No tax
  modelled; only the count of taxable events is reported.
- One realised path of history. 39.8 years is one sample, and the 6.3-point
  equity-bond gap that drives everything here is itself a historical accident
  that need not repeat.

Not investment advice, and I am not a licensed adviser. This measures how an
allocation rule behaved on past data.
