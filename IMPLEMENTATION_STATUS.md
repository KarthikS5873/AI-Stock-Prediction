# Local build
The new main branch contains backend/ (API, model training, feeds, persistence, migration and tests), frontend/ (React, styles, component tests and browser workflow), start.cmd, Compose configuration, environment example and documentation. No files were taken from the separate checkout. No upload is authorized yet.

## Verification on 17 December 2026

- Backend pytest passed 6 tests with four dependency warnings. These include local authentication and ownership, portfolio valuation, profile history, mocked AMFI parser and cache, purged date split, model training, artifact loading, inference, SHAP, LIME, ablation and prediction logs. Test market series are fixtures.
- Vitest passed two component checks. Production Vite build succeeded with a large chunk warning. Chrome Playwright passed registration, onboarding, risk result, portfolio creation, holding submission, mobile heading and sign-out. Market calls and the post-edit portfolio read were intercepted. Real portfolio calculations were separately tested against fixtures.
- The built page and health endpoint responded successfully in FastAPI TestClient. One TCS bundle loaded, an unauthenticated profile returned 401 and the OpenAPI document exposed 21 paths. SQLite Alembic reported revision 0001. Compose configuration validated. No hosted deployment was attempted.
- Public requests returned 496 TCS and 496 INFY observations, 495 NIFTY index observations, 14,287 AMFI scheme records, MFAPI scheme 120503 and ten Google News items. The separate NSE constituent CSV endpoints timed out. A successful index quote does not establish constituent coverage.
- Four individual models trained on observed TCS history. All three tree explainers and LSTM ablation ran on the local bundle. On 84 held-out 5-session targets the zero-return RMSE was 5.251%, versus 5.729% for Random Forest, 5.441% for XGBoost, 5.717% for LightGBM and 5.348% for LSTM. These errors are descriptive, not claims of predictive skill. Data and bundles stay out of Git.

## Remaining validation

1. Retry backend/refresh.py against NSE. Verify all constituents and stock-level data before relying on screening or personalized picks. Check fundamentals coverage independently.
2. Supply audited historical membership including departed constituents, validate ticker mapping and gaps, run pooled training as in MODEL_DOCUMENTATION.md and evaluate against individual models. Only the fixture-based pooled workflow has run. Other stock bundles require separate training.
3. Exercise the Supabase auth and PostgreSQL migration with two users, test RLS and background refresh, and build and start Docker on a configured host. Complete the deployment controls listed in DEPLOYMENT.md. Some screens share a route, including explainability and stock research. Portfolio history is a reconstructed basket, not a trade ledger.
4. Review the local version before granting separate push approval. The configured destination is https://github.com/KarthikS5873/AI-Stock-Prediction.git on main.
