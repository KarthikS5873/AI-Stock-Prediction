# Local verification on 22 December 2026

The Windows workspace trained 50 individual bundles and a three-model pooled ensemble. The market cache includes the NIFTY index, the current 50 stocks and eight former members. Ten missing terminal closes were recovered using the dated NSE file. The most recent completed price date at verification was 21 December.

| Five-session evaluation | Ensemble RMSE | Zero RMSE | Observed coverage of nominal 90% range |
|---|---:|---:|---:|
| Mean of 50 individual test metrics | 3.8086% | 3.8057% | 79.16% |
| Pooled test, 7,400 targets | 3.6623% | 3.6677% | 91.39% |

Individual ensembles beat zero for 21 stocks. The pooled test spanned 27 April through 7 December 2026 including target dates. Pooled direction agreement was 48.15%. The small RMSE difference does not demonstrate consistent predictive skill. Individual histories and test periods vary. These rows cannot be compared as a matched experiment. See [method and data provenance](MODEL_DOCUMENTATION.md).

## Checks

* SQLite migration at 0001, 13 backend tests, three frontend tests, production build and Chrome workflow passed. A FastAPI smoke test using an isolated database with observed market records verified all 50 screener forecasts, 100 individual and pooled results, private logs and a three-stock portfolio.
* Chrome exercised onboarding, TCS and INFY comparison, setting a position and recording a buy with trained models. Unrelated browser feeds were intercepted. Separate live checks returned AMFI records, MFAPI data, news and INFY financial data.
* CI includes a Windows workflow and an isolated PostgreSQL migration and portfolio visibility check using Supabase role stubs. These CI jobs, Docker deployment and real hosted Supabase auth remain unverified. No remote publication was performed.
