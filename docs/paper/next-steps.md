# Next steps: ML trading paper

Written 2026-12-08. State: the study ran once; 0 of 12 strategies passed.

## Where things stand

- Pre-registration: `0d64c93` (2026-12-01). Code and Amendment 1: `849c294` (2026-12-02). Frozen data manifest: `873c4c3` (2026-12-04).
- The study ran once on 2026-12-07 with that exact code and data. Output is in `results/ml/results.md` and `results.json`, **not yet committed**.
- Result: no model beat buy-and-hold in both halves. Break-even round-trip costs were 0.115% to 0.32% against the 0.2% primary cost.
- The draft in `docs/paper/ml-trading-draft.md` has no Results or Discussion yet.

## Steps, in order

1. **Commit the results alone** (`results/ml/results.md`, `results/ml/results.json`). This timestamps the run after the data. Leave `results_run.log` out; it is just console noise.
2. **Write Results** in `ml-trading-draft.md` straight from `results.md`: the 12-strategy table, the baselines, cost sensitivity and break-even costs, regime split, bootstrap intervals. State H1 to H3 as supported, partly supported or mixed, using the numbers. Anything beyond the pre-registered tables is labelled exploratory.
3. **Report the caveats in the paper:** 67 MLP convergence warnings (max 300 iterations, not tuned); 10 BTC and 15 ETH zero-volume hours kept as pre-registered; Kestrel baseline uses bounded indicator windows; execution at the bar close with no slippage; the author already knew the broad market path.
4. **Write Discussion:** a small timing edge exists (hit rate 52 to 54%, several models beat random timing) but fees mostly erase it; complex models did not win consistently; the pass bar was strict by design.
5. **Fill the placeholders:** the three commit hashes, the two data SHA-256 hashes, the real abstract sentences.
6. **Verify every citation** by opening the paper itself. Still unverified: Bysik and Ślepaczuk preprint, Alessandretti et al.
7. **Check Bitstamp's terms** before publishing any raw data; otherwise publish only the fetch script and the hashes.
8. **Write the AI-use and authorship statement in your own words.** You must be able to explain the walk-forward test, the pass bar and the Deflated Sharpe logic on a whiteboard.
9. **Get a reader** (your AP Stats teacher) to check the bootstrap and the multiple-testing logic.
10. **Decide how to publish:** public repo with README, LICENSE and pinned requirements; keep trading keys out of everything.

## Do not

- Rerun the study to get a better number. A crash fix is fine and gets logged as an amendment; a new result is not.
- Add features, models or thresholds after seeing results.
- Present exploratory slices (regimes, per-asset comparisons) as findings.

## Separate work

- The Q3 savings paper is closer to finished; it still needs the pre-registered extensions (contribution as a fraction of portfolio, rolling start dates, bootstrap).
- Your allocation code changes are still uncommitted.
