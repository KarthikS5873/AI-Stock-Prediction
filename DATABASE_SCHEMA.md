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

Investor and portfolio foreign keys are indexed and cascade on parent deletion. The [Supabase migration](supabase/migrations/20261222060438_deploy_folio_tables.sql) enables RLS on all 13 tables. Authenticated clients can read only their own investor records, excluding password hashes. Both holdings and transaction policies check ownership through the parent portfolio. Caches, local sessions and the model registry have no client policies. Writes go through the API with explicit ownership checks using a protected backend connection. Keep the legacy Alembic bootstrap separate from the Supabase migration history.
