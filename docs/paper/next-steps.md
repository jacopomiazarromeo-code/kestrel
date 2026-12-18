# Next steps: ML trading paper

Updated 2026-12-18. The paper in `ml-trading-draft.md` is complete except for
the repository link in section 9.

## Before submitting

1. **Author's statement:** done, approved by the author (2026-12-18). Keep the
   spreadsheet it mentions, and be ready to explain the walk-forward test, the pass
   bar and the Deflated Sharpe logic on a whiteboard.
2. **Make the repository public, then add its link** (section 9). Ready as of
   2026-12-18: MIT license, pinned requirements, README section, pattern scan of the
   full history (no keys found), and all tests passing in a fresh install.
3. **Read the sources you cite.** Done, per the author (2026-12-18). The table below
   lists what Claude checked separately.
4. **Outside reader:** the author decided to skip this (2026-12-18).
5. **Decide on a reproducibility replay.** The study has been run once. Running it
   again on the frozen data, with the output sent to a separate file, would confirm
   that the tables regenerate. If you do it, say so in the paper. It must not
   replace the committed results.

## What Claude checked for each source

| source | checked on 2026-12-18 |
|---|---|
| Bysik and Ślepaczuk 2026 | preprint text: cost model, benchmark test, conclusion |
| Alessandretti et al. 2018 | arXiv version: abstract, data, fee results |
| Sebastião and Godinho 2021 | article text: abstract, costs, conclusions |
| Gu, Kelly and Xiu 2020 | abstract (NBER version) and publication record |
| Harvey, Liu and Zhu 2016 | abstract (NBER version) and publication record |
| Fischer and Krauss 2018 | abstract and publication record |
| Bailey and López de Prado 2014 | publication record only |
| Bailey et al. 2016 | publication record only; volume and issue not confirmed, so left out |
| López de Prado 2018 (book) | not opened |

## Do not

- Rerun the study to get a better number, or replace the committed results.
- Add features, models or thresholds after seeing results.
- Present exploratory slices (regimes, per-asset comparisons, the up-bar
  benchmark) as findings.

## Separate work

- The Q3 savings paper still needs its planned extensions (contribution as a
  fraction of portfolio, rolling start dates, bootstrap).
- The allocation code changes are still uncommitted.
