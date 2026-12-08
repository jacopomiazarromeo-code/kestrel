# Results: 0 of 12 strategies passed the pre-registered bar

| asset | model | delta | net Sharpe | B&H Sharpe | margin H1 | margin H2 | null p | DSR | DSR strict | trades/yr | in market | hit | passed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC/USD | logistic | 0.0 | -0.59 | 0.81 | -1.02 | -2.11 | 0.286 | 0.00 | 0.00 | 338 | 68% | 0.529 | no |
| BTC/USD | logistic | 0.05 | 0.06 | 0.81 | -0.71 | -1.01 | 0.002 | 0.06 | 0.02 | 118 | 8% | 0.529 | no |
| BTC/USD | gbt | 0.0 | -0.65 | 0.81 | -0.88 | -2.50 | 0.001 | 0.00 | 0.00 | 452 | 53% | 0.542 | no |
| BTC/USD | gbt | 0.05 | -0.88 | 0.81 | -0.84 | -3.42 | 0.001 | 0.00 | 0.00 | 385 | 27% | 0.542 | no |
| BTC/USD | mlp | 0.0 | -0.55 | 0.81 | -0.83 | -2.26 | 0.001 | 0.00 | 0.00 | 437 | 56% | 0.534 | no |
| BTC/USD | mlp | 0.05 | -0.37 | 0.81 | -0.42 | -2.69 | 0.001 | 0.00 | 0.00 | 360 | 28% | 0.534 | no |
| ETH/USD | logistic | 0.0 | -0.36 | 0.86 | -0.89 | -1.82 | 0.125 | 0.00 | 0.00 | 365 | 52% | 0.524 | no |
| ETH/USD | logistic | 0.05 | 0.43 | 0.86 | -0.71 | -0.08 | 0.002 | 0.28 | 0.13 | 121 | 8% | 0.524 | no |
| ETH/USD | gbt | 0.0 | -0.47 | 0.86 | -0.96 | -1.99 | 0.052 | 0.00 | 0.00 | 409 | 49% | 0.533 | no |
| ETH/USD | gbt | 0.05 | -0.12 | 0.86 | -0.45 | -1.98 | 0.001 | 0.02 | 0.00 | 268 | 19% | 0.533 | no |
| ETH/USD | mlp | 0.0 | 0.01 | 0.86 | -0.46 | -1.53 | 0.001 | 0.05 | 0.01 | 407 | 50% | 0.536 | no |
| ETH/USD | mlp | 0.05 | 0.21 | 0.86 | -0.49 | -1.15 | 0.001 | 0.12 | 0.04 | 283 | 22% | 0.536 | no |

## Baselines (primary cost, out-of-sample)

| asset | rule | total return | Sharpe | max drawdown |
|---|---|---|---|---|
| BTC/USD | buy_and_hold | +727.2% | 0.81 | -77.1% |
| BTC/USD | cash | +0.0% | 0.00 | 0.0% |
| BTC/USD | kestrel_rule | -40.9% | -0.53 | -53.9% |
| ETH/USD | buy_and_hold | +1181.3% | 0.87 | -81.2% |
| ETH/USD | cash | +0.0% | 0.00 | 0.0% |
| ETH/USD | kestrel_rule | +16.5% | 0.22 | -36.1% |
