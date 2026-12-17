# Forecast method

Target = adjusted close after H observed trading sessions divided by adjusted close at the forecast date, minus one. Default H is 5. Use --horizon 1 through 60 during training. Missing provider days can change the calendar horizon. Only observed daily rows are used.

From backend, run `../.venv/Scripts/python train.py TCS --horizon 5`. Restart FastAPI to load the artifact. Never load untrusted joblib files. Keep the training and serving dependency versions identical.

The feature schema comprises 1, 5 and 20-session returns, 20-session return volatility, price relative to its 20-session average, high-low range relative to close and change in log volume. LSTM uses ten consecutive feature rows and training-only scaling. Random Forest, XGBoost and LightGBM use the final feature vector. Model selection compares depths 3 and 6 or recurrent widths 12 and 24 by validation MSE.

Ordered dates use 65%, 17% and 18% train, validation and test blocks. Training and validation labels reaching the following block are purged. Evaluation reports MAE, RMSE, R² and sign agreement against a zero-return forecast. Overlapping labels are dependent. No calibrated confidence interval or guaranteed performance is implied.

## Pooled training

Supply an audited CSV with header symbol,start,end and inclusive ISO dates, one row per index membership period, including departures and reentries. Use NSE symbols without .NS. Run `../.venv/Scripts/python train.py POOLED --membership data/membership.csv`. The caller must verify membership coverage and historical ticker mappings. The trainer stops on absent histories. Provider coverage for delisted names may require another licensed source. Current index lists alone cannot support historical membership claims.

A common date split prevents cross-stock look-ahead. Symbol indicators identify training stocks. Validation inverse-MSE weights favor lower error, normalized to sum to one. This heuristic ignores error covariance. Compare the ensemble with its base models, zero return and a separate individual forest per sufficiently represented test stock. Metrics are in model metadata. A current stock without a trained identity cannot request pooled inference.

SHAP TreeExplainer provides local signed contributions and average absolute effects on a training sample of up to 100 rows. LIME approximates a local tree model using the same background. LSTM ablation replaces each feature across the sequence with its training mean. Explanations for pooled forecasts describe a selected component, not the combined ensemble. None establishes causation.
