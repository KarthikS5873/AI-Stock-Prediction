# Verification on 22 December 2026

The later [direction experiment](DIRECTION_RESULTS.md) replayed these 10,775 individual observations. Equal-weight stock accuracy rose from 50.32% to 51.25%. Overall accuracy rose from 50.25% to 51.18%, versus 50.83% for always predicting down. The improvement is uncertain. The separate classifier leaves the return estimates below unchanged.

The Windows workspace trained 50 individual bundles and a three-model pooled ensemble. The market cache includes the NIFTY index, the current 50 stocks and eight former members. Ten missing terminal closes were recovered using the dated NSE file. The most recent completed price date at verification was 21 December.

| Five-session evaluation | RMSE | MAE | Zero RMSE | 90% range coverage | Mean range width |
|---|---:|---:|---:|---:|---:|
| Prior individual mean | 3.8086% | 2.9148% | 3.8057% | 79.16% | 9.41 pp |
| Updated individual mean | 3.8046% | 2.9085% | 3.8057% | 88.47% | 13.24 pp |
| Retained pooled model | 3.6623% | 2.7494% | 3.6677% | 91.39% | 12.47 pp |
| Pooled candidate, excluded | 3.6627% | 2.7519% | 3.6677% | 91.27% | 13.04 pp |

The replay used the same observed input windows and adjusted returns for each old and new pair. The individual results average 50 stock metrics equally across 10,775 targets. RMSE improved for 32 stocks. The updated ensemble beat zero return for 22 stocks, up from 21. Direction agreement changed from 50.26% to 50.32%. Wider ranges account for part of the coverage gain. The average 90% interval score (width plus 20 times the distance outside the range, in percentage points) improved from 18.80 to 17.95.

The pooled test covered 7,400 targets spanning 27 April through 7 December 2026 including target dates. The retained model had 48.15% direction agreement. The individual and pooled windows differ. The release decision considered previously inspected historical results. They do not establish reliable future performance. See [method and data provenance](MODEL_DOCUMENTATION.md).

## Checks

* SQLite tests, frontend tests, the production build, local policy tests and Chrome workflows passed. A FastAPI smoke test using an isolated database with observed market records verified all 50 screener forecasts, 100 individual and pooled results, private logs and a three-stock portfolio.
* Chrome exercised onboarding, TCS and INFY comparison, setting a position and recording a buy with trained models. Unrelated browser feeds were intercepted. Separate live checks returned AMFI records, MFAPI data, news and INFY financial data.
* The hosted Supabase project has 13 RLS-enabled tables, email confirmation, two private buckets, four Realtime sources and an active JWT-protected Edge Function. Live checks covered project settings, the signing-key endpoint, the Realtime connection and anonymous access denials. The default browser suite simulates hosted requests. The separate [live smoke test](supabase/README.md#validation) requires private credentials.
