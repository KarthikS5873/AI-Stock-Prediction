# Five-session stock direction

**Stock Extra Trees** won the stock-specific validation. All training outcomes matured before 2026-01-27. The first experiment selected **Session-balanced Vote** using 30,400 observations from dated NIFTY members from 2023-08-01 through 2026-01-23. The stock-specific experiment followed inspection of the first experiment's test results and is exploratory.

The test compares 50 current stocks individually from 2026-01-27 through 2026-12-21 including maturity dates. All 10,775 observations count, including 22 flat returns. Stocks with shorter histories begin later. These same historical holdouts informed earlier releases. A prospective test is still needed.

## Pooled validation

The three expanding windows use only labels that matured before the next window. Selection maximizes the weakest window's average of accuracy and balanced accuracy, breaking ties by the three-window mean. Each cell shows accuracy and balanced accuracy.

| Model | 2024-07-31 to 2025-01-22 | 2025-01-23 to 2025-07-21 | 2025-07-22 to 2026-01-23 |
|---|---:|---:|---:|
| Logistic | 49.05% / 50.62% | 52.82% / 50.53% | 52.95% / 52.36% |
| Extra Trees | 48.78% / 50.34% | 53.88% / 52.10% | 51.84% / 49.83% |
| Boosting | 45.78% / 46.83% | 54.34% / 53.08% | 51.49% / 49.84% |
| Session-balanced Logistic | 52.40% / 52.51% | 49.98% / 49.95% | 50.41% / 50.63% |
| Session-balanced Extra Trees | 51.17% / 51.19% | 51.42% / 50.91% | 50.72% / 50.43% |
| Session-balanced Boosting | 51.05% / 51.23% | 52.14% / 51.56% | 50.90% / 50.60% |
| Close pressure | 53.12% / 53.53% | 51.86% / 52.35% | 50.97% / 50.87% |
| Short reversal | 52.48% / 52.69% | 50.03% / 50.33% | 50.41% / 50.39% |
| Vote | 48.76% / 50.25% | 52.87% / 51.08% | 52.16% / 50.35% |
| Session-balanced Vote | 51.78% / 51.93% | 51.32% / 50.96% | 51.20% / 51.07% |

## Stock-specific validation

Each stock has three purged folds on its own timeline before the common cutoff. The same worst-window selection rule uses equal stock weights within each fold. The stocks are individual series throughout their histories, regardless of index membership.

| Model | First | Second | Third |
|---|---:|---:|---:|
| Stock logistic | 49.77% / 53.08% | 50.81% / 51.15% | 51.69% / 51.74% |
| Stock Extra Trees | 50.88% / 53.69% | 50.79% / 51.18% | 53.04% / 52.93% |
| Stock boosting | 50.92% / 53.14% | 50.12% / 50.82% | 51.35% / 51.10% |
| Stock neighbors | 56.13% / 51.29% | 50.26% / 50.48% | 51.90% / 50.67% |
| Stock vote | 52.10% / 53.79% | 50.37% / 50.83% | 52.94% / 52.45% |
| Stock trend | 55.85% / 48.12% | 49.46% / 47.30% | 49.48% / 47.12% |

## Matched test

Previous uses the sign of the individual return ensemble. Stock mean weights the tickers equally. Overall weights the observations equally. Balanced accuracy averages up and down recall on non-flat moves.

| Model | Stock mean | Overall | Balanced | Called up |
|---|---:|---:|---:|---:|
| Previous | 50.32% | 50.25% | 50.72% | 69.65% |
| Always up | 48.85% | 48.97% | 50.00% | 100.00% |
| Always down | 50.95% | 50.83% | 50.00% | 0.00% |
| Logistic | 49.66% | 49.67% | 50.31% | 79.02% |
| Extra Trees | 50.46% | 50.54% | 51.33% | 86.64% |
| Boosting | 50.00% | 50.03% | 50.35% | 61.53% |
| Session-balanced Logistic | 49.19% | 49.17% | 49.21% | 46.72% |
| Session-balanced Extra Trees | 49.95% | 49.94% | 50.04% | 50.13% |
| Session-balanced Boosting | 49.88% | 49.84% | 49.93% | 49.56% |
| Close pressure | 47.93% | 47.99% | 48.04% | 47.45% |
| Short reversal | 49.79% | 49.86% | 49.89% | 46.26% |
| Vote | 48.55% | 48.57% | 49.21% | 79.25% |
| Session-balanced Vote | 49.01% | 48.97% | 49.02% | 47.58% |
| Stock logistic | 50.60% | 50.54% | 50.89% | 62.85% |
| Stock Extra Trees | 51.25% | 51.18% | 51.59% | 66.22% |
| Stock boosting | 50.40% | 50.33% | 50.71% | 65.02% |
| Stock neighbors | 50.03% | 49.95% | 50.50% | 74.21% |
| Stock vote | 50.76% | 50.70% | 51.18% | 70.12% |
| Stock trend | 49.43% | 49.40% | 49.47% | 48.37% |

The selected model improved on 28 stocks, tied on 2 and declined on 20. Its overall change versus Previous has an approximate 95% interval of -0.75 to +2.65 percentage points using 2,000 paired circular bootstrap samples of 20-session blocks with all stocks on each date. This measures sampling uncertainty on the historical test only.

## Per-stock results

| Stock | Observations | Previous | Selected | Change (pp) | Always up |
|---|---:|---:|---:|---:|---:|
| ADANIENT | 217 | 53.00% | 57.14% | +4.15 | 50.69% |
| ADANIPORTS | 217 | 49.31% | 58.53% | +9.22 | 54.38% |
| APOLLOHOSP | 217 | 59.45% | 62.21% | +2.76 | 62.67% |
| ASIANPAINT | 217 | 58.53% | 55.76% | -2.76 | 48.39% |
| AXISBANK | 217 | 57.60% | 49.31% | -8.29 | 54.38% |
| BAJAJ-AUTO | 217 | 45.62% | 43.32% | -2.30 | 52.07% |
| BAJAJFINSV | 217 | 40.55% | 50.69% | +10.14 | 44.70% |
| BAJFINANCE | 217 | 61.75% | 57.60% | -4.15 | 50.23% |
| BEL | 217 | 58.99% | 57.14% | -1.84 | 47.93% |
| BHARTIARTL | 217 | 42.40% | 42.86% | +0.46 | 44.70% |
| BSE | 217 | 62.21% | 66.36% | +4.15 | 54.38% |
| CIPLA | 217 | 52.07% | 47.00% | -5.07 | 53.00% |
| COALINDIA | 217 | 45.16% | 56.22% | +11.06 | 45.16% |
| DRREDDY | 217 | 57.14% | 48.85% | -8.29 | 55.76% |
| EICHERMOT | 217 | 50.69% | 50.69% | +0.00 | 56.22% |
| ETERNAL | 217 | 61.75% | 48.39% | -13.36 | 62.21% |
| GRASIM | 217 | 47.93% | 56.68% | +8.76 | 51.15% |
| HCLTECH | 217 | 47.00% | 49.77% | +2.76 | 46.54% |
| HDFCBANK | 217 | 45.62% | 38.25% | -7.37 | 45.16% |
| HDFCLIFE | 217 | 40.55% | 47.00% | +6.45 | 41.94% |
| HINDALCO | 217 | 47.93% | 53.92% | +5.99 | 48.85% |
| HINDUNILVR | 217 | 41.94% | 41.01% | -0.92 | 41.01% |
| ICICIBANK | 217 | 53.00% | 53.46% | +0.46 | 54.84% |
| INDIGO | 217 | 49.31% | 52.53% | +3.23 | 50.69% |
| INFY | 217 | 41.47% | 47.00% | +5.53 | 46.54% |
| ITC | 217 | 38.71% | 50.23% | +11.52 | 47.47% |
| JIOFIN | 142 | 61.27% | 61.27% | +0.00 | 32.39% |
| JSWSTEEL | 217 | 57.14% | 60.37% | +3.23 | 56.22% |
| KOTAKBANK | 217 | 45.16% | 53.46% | +8.29 | 51.61% |
| LT | 217 | 50.69% | 47.00% | -3.69 | 50.23% |
| M&M | 217 | 46.08% | 51.15% | +5.07 | 45.16% |
| MARUTI | 217 | 53.46% | 45.62% | -7.83 | 41.47% |
| MAXHEALTH | 217 | 54.84% | 46.54% | -8.29 | 55.30% |
| NESTLEIND | 217 | 50.23% | 49.77% | -0.46 | 47.00% |
| NTPC | 217 | 48.39% | 46.54% | -1.84 | 44.24% |
| ONGC | 217 | 46.54% | 50.23% | +3.69 | 48.39% |
| POWERGRID | 217 | 47.93% | 42.40% | -5.53 | 47.93% |
| RELIANCE | 217 | 56.22% | 63.13% | +6.91 | 45.62% |
| SBILIFE | 217 | 43.78% | 49.77% | +5.99 | 44.70% |
| SBIN | 217 | 58.99% | 47.00% | -11.98 | 50.69% |
| SHRIRAMFIN | 217 | 40.55% | 45.62% | +5.07 | 41.01% |
| SUNPHARMA | 217 | 58.99% | 52.07% | -6.91 | 57.60% |
| TATACONSUM | 217 | 41.47% | 48.39% | +6.91 | 46.08% |
| TATASTEEL | 217 | 54.84% | 47.93% | -6.91 | 49.77% |
| TCS | 217 | 46.08% | 47.00% | +0.92 | 38.71% |
| TECHM | 217 | 55.30% | 50.69% | -4.61 | 47.93% |
| TITAN | 217 | 47.47% | 53.92% | +6.45 | 50.23% |
| TMPV | 217 | 45.16% | 51.61% | +6.45 | 39.17% |
| TRENT | 217 | 44.70% | 52.53% | +7.83 | 52.07% |
| ULTRACEMCO | 217 | 51.15% | 56.68% | +5.53 | 47.93% |
