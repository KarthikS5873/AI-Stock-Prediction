# Storage

SQLAlchemy definitions in backend/db.py specify full field types and indexes. All tables have a UUID primary key and an indexed creation timestamp.

| Table | Fields and relationship |
|---|---|
| investor_profiles | Unique email, name, optional Argon2 hash. On Supabase the primary key references auth.users. |
| local_sessions | Investor, unique token digest and expiry. Used only by SQLite login. |
| risk_profiles | Investor, score and category, appended for every submission. |
| risk_questionnaire_responses | Investor, risk profile and ordered answer array, committed with the profile. |
| prediction_logs | Investor, indexed symbol and JSON result with model metadata. |
| portfolios | Investor and portfolio name unique together. |
| portfolio_holdings | Portfolio and symbol unique together, share quantity and average cost. |
| portfolio_transactions | Portfolio, symbol, quantity, cost and change action. Records position revisions. |
| watchlists | Unique investor and symbol pair. |
| market_data | Unique key for constituents, prices or ratios, source, JSON payload and fetch time. |
| mutual_fund_data | Same cache structure for AMFI and individual scheme histories. |
| news_data | Same cache structure by query. |
| model_registry | Same structure keyed by versioned artifact filename with model metadata. |

Investor and portfolio foreign keys are indexed and cascade on parent deletion. PostgreSQL migration 0001 enables RLS, removes direct grants for anonymous and authenticated clients and restores authenticated owner reads for investor records only. Position reads check portfolio ownership. Writes go through the API with explicit ownership checks. Cache, local sessions and model registry have no client policies. The database connection must be a protected backend role with required privileges. Use a dedicated Supabase database and review policies before exposing the application. The migration assumes a fresh schema and a working auth.uid() function. Its downgrade requires backup restoration.
