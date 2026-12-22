# Forecast method

From backend run `../.venv/Scripts/python train.py TCS INFY`, or substitute `NIFTY50` to train current constituents individually. The target is the fractional adjusted close change after five observed index sessions by default. Use `--horizon` from 1 to 60 if history permits. Restart the API after training. Only load trusted local joblib files made with compatible dependencies. Bundles from the previous feature schema require retraining.

## Observations

Yahoo daily data covers up to five years. The app excludes today's bar until 16:00 India time and rejects failed refreshes, observations older than five days and mismatched stock/index endpoints. Stock gaps relative to the observed NIFTY index break the feature and target windows. This proxy calendar cannot detect every session missing from both sources. No prices are interpolated.

For a null terminal Yahoo close the app can use an [NSE daily equity file](https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_21122026.csv). It requires the correct EQ symbol and date, valid OHLCV, matching previous close and no adjustment difference on the previous row. The terminal official close anchors the adjusted series. This does not reconstruct historical corporate actions.

## Evaluation

Features include returns over 1, 5 and 20 sessions, volatility, trend, daily range, volume change, relative volume, normalized RSI, ATR, MACD and band position. Tree models use the final vector, and the LSTM uses ten vectors with training-only scaling. Explanations describe a component model. They do not establish causes.

Two expanding folds start validation at 40% and 54% of labelled dates. Each model selects depth 3 or 6 (LSTM width 12 or 24) by combined validation MSE. Inverse-MSE weights blend the models. Each validation fold learns stock indicators and scaling only from its own training rows. The folds inform model selection, so their scores are optimistic.

For an individual stock, fit a slope through the origin using the blended out-of-fold predictions and realized validation returns. Bound it to [0, 1] and shrink it toward the previous conservative multiplier of 0.1. The weight on the slope is the sum of squared predictions divided by that same sum plus a penalty. The penalty equals the horizon times the number of models times the mean squared validation return. This heuristic limits amplification of weak signals with overlapping targets. Pooled models retain the validation grid of 0.1, 0.25, 0.5 and 1.

Final fits use the first 68% of dates. The next 14% calibrate a symmetric range. For individual models, divide absolute calibration errors by the 20-session volatility observed at each origin. Floor volatility at its training-only tenth percentile with a numerical minimum of 1e-8. Take the sorted score at one-based rank `min(n, ceil(0.9 * (n + 1)))` and multiply by floored volatility at prediction time. Pooled models use a fixed 90th percentile of absolute calibration errors. Previously trained fixed-width bundles remain readable.

Targets crossing boundaries are purged. The last 18% measure errors and empirical coverage against zero return. Overlapping horizons and shared market moves make targets dependent. Coverage can fall below 90%. Pooled ranges use pool-wide residuals, while comparison RMSE is ticker-specific. The [release comparison](IMPLEMENTATION_STATUS.md) uses historical holdouts already inspected during development. A prospective evaluation on later sessions is still needed.

## Dated membership

`membership.py` converts [MarketCalls intervals at a pinned revision](https://raw.githubusercontent.com/marketcalls/india-index-pit-universe/10bd1e25f93327b8b2d5f199ffcdc23bfe4c9b97/broad/intervals/NIFTY50.csv) to CSV with symbol,start,end inclusive. The research window covers 1 August 2023 through 30 November 2026. It excludes temporary demerger lines, checks 50 unique ordinary members each day and uses current ticker aliases. This third-party reconstruction has not been independently audited.

Run `train.py POOLED --membership data/nifty-history.csv`. Membership is evaluated on the forecast origin. Exits can occur before the target matures. The pool uses three tree models with training-symbol indicators. Entrants unseen during fitting have all-zero indicators. Pooled availability follows membership on the last evaluated origin. Rebuild on newer dated history as membership changes. Never project the current list backwards.
