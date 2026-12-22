-- Fresh workspace only. Stop on any conflicting table. Do not also run Alembic 0001.

SET LOCAL search_path = public, pg_catalog;

CREATE TABLE investor_profiles (
	email VARCHAR(320) NOT NULL,
	name VARCHAR(80) NOT NULL,
	password_hash VARCHAR,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (email)
);

CREATE INDEX ix_investor_profiles_created_at ON investor_profiles (created_at);

ALTER TABLE public.investor_profiles ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.investor_profiles FROM PUBLIC, anon, authenticated;

ALTER TABLE public.investor_profiles ADD CONSTRAINT auth_owner FOREIGN KEY (id) REFERENCES auth.users(id) ON DELETE CASCADE;

GRANT SELECT (id, created_at, name, email) ON public.investor_profiles TO authenticated;

CREATE POLICY own_rows ON public.investor_profiles FOR SELECT TO authenticated USING (id = (select auth.uid()));

CREATE TABLE market_data (
	key VARCHAR NOT NULL,
	source VARCHAR NOT NULL,
	payload JSON NOT NULL,
	fetched TIMESTAMP WITH TIME ZONE NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (key)
);

CREATE INDEX ix_market_data_created_at ON market_data (created_at);

ALTER TABLE public.market_data ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.market_data FROM PUBLIC, anon, authenticated;

CREATE TABLE model_registry (
	key VARCHAR NOT NULL,
	source VARCHAR NOT NULL,
	payload JSON NOT NULL,
	fetched TIMESTAMP WITH TIME ZONE NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (key)
);

CREATE INDEX ix_model_registry_created_at ON model_registry (created_at);

ALTER TABLE public.model_registry ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.model_registry FROM PUBLIC, anon, authenticated;

CREATE TABLE mutual_fund_data (
	key VARCHAR NOT NULL,
	source VARCHAR NOT NULL,
	payload JSON NOT NULL,
	fetched TIMESTAMP WITH TIME ZONE NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (key)
);

CREATE INDEX ix_mutual_fund_data_created_at ON mutual_fund_data (created_at);

ALTER TABLE public.mutual_fund_data ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.mutual_fund_data FROM PUBLIC, anon, authenticated;

CREATE TABLE news_data (
	key VARCHAR NOT NULL,
	source VARCHAR NOT NULL,
	payload JSON NOT NULL,
	fetched TIMESTAMP WITH TIME ZONE NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (key)
);

CREATE INDEX ix_news_data_created_at ON news_data (created_at);

ALTER TABLE public.news_data ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.news_data FROM PUBLIC, anon, authenticated;

CREATE TABLE local_sessions (
	digest VARCHAR NOT NULL,
	expires TIMESTAMP WITH TIME ZONE NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (digest),
	FOREIGN KEY(investor_id) REFERENCES investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_local_sessions_created_at ON local_sessions (created_at);

CREATE INDEX ix_local_sessions_investor_id ON local_sessions (investor_id);

ALTER TABLE public.local_sessions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.local_sessions FROM PUBLIC, anon, authenticated;

CREATE TABLE portfolios (
	name VARCHAR NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (investor_id, name),
	FOREIGN KEY(investor_id) REFERENCES investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_portfolios_created_at ON portfolios (created_at);

CREATE INDEX ix_portfolios_investor_id ON portfolios (investor_id);

ALTER TABLE public.portfolios ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.portfolios FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.portfolios TO authenticated;

CREATE POLICY own_rows ON public.portfolios FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

CREATE TABLE prediction_logs (
	symbol VARCHAR NOT NULL,
	result JSON NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(investor_id) REFERENCES investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_prediction_logs_created_at ON prediction_logs (created_at);

CREATE INDEX ix_prediction_logs_investor_id ON prediction_logs (investor_id);

CREATE INDEX ix_prediction_logs_symbol ON prediction_logs (symbol);

ALTER TABLE public.prediction_logs ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.prediction_logs FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.prediction_logs TO authenticated;

CREATE POLICY own_rows ON public.prediction_logs FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

CREATE TABLE risk_profiles (
	score INTEGER NOT NULL,
	category VARCHAR NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(investor_id) REFERENCES investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_risk_profiles_created_at ON risk_profiles (created_at);

CREATE INDEX ix_risk_profiles_investor_id ON risk_profiles (investor_id);

ALTER TABLE public.risk_profiles ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.risk_profiles FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.risk_profiles TO authenticated;

CREATE POLICY own_rows ON public.risk_profiles FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

CREATE TABLE watchlists (
	symbol VARCHAR NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (investor_id, symbol),
	FOREIGN KEY(investor_id) REFERENCES investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_watchlists_created_at ON watchlists (created_at);

CREATE INDEX ix_watchlists_investor_id ON watchlists (investor_id);

ALTER TABLE public.watchlists ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.watchlists FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.watchlists TO authenticated;

CREATE POLICY own_rows ON public.watchlists FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

CREATE TABLE portfolio_holdings (
	portfolio_id UUID NOT NULL,
	symbol VARCHAR NOT NULL,
	quantity FLOAT NOT NULL,
	cost FLOAT NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (portfolio_id, symbol),
	FOREIGN KEY(portfolio_id) REFERENCES portfolios (id) ON DELETE CASCADE
);

CREATE INDEX ix_portfolio_holdings_created_at ON portfolio_holdings (created_at);

CREATE INDEX ix_portfolio_holdings_portfolio_id ON portfolio_holdings (portfolio_id);

ALTER TABLE public.portfolio_holdings ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.portfolio_holdings FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.portfolio_holdings TO authenticated;

CREATE POLICY own_rows ON public.portfolio_holdings FOR SELECT TO authenticated USING (exists (select 1 from public.portfolios p where p.id = portfolio_holdings.portfolio_id and p.investor_id = (select auth.uid())));

CREATE TABLE portfolio_transactions (
	action VARCHAR NOT NULL,
	portfolio_id UUID NOT NULL,
	symbol VARCHAR NOT NULL,
	quantity FLOAT NOT NULL,
	cost FLOAT NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(portfolio_id) REFERENCES portfolios (id) ON DELETE CASCADE
);

CREATE INDEX ix_portfolio_transactions_created_at ON portfolio_transactions (created_at);

CREATE INDEX ix_portfolio_transactions_portfolio_id ON portfolio_transactions (portfolio_id);

ALTER TABLE public.portfolio_transactions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.portfolio_transactions FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.portfolio_transactions TO authenticated;

CREATE POLICY own_rows ON public.portfolio_transactions FOR SELECT TO authenticated USING (exists (select 1 from public.portfolios p where p.id = portfolio_transactions.portfolio_id and p.investor_id = (select auth.uid())));

CREATE TABLE risk_questionnaire_responses (
	risk_id UUID NOT NULL,
	answers JSON NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(risk_id) REFERENCES risk_profiles (id),
	FOREIGN KEY(investor_id) REFERENCES investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_risk_questionnaire_responses_created_at ON risk_questionnaire_responses (created_at);

CREATE INDEX ix_risk_questionnaire_responses_investor_id ON risk_questionnaire_responses (investor_id);

CREATE INDEX ix_risk_questionnaire_responses_risk_id ON risk_questionnaire_responses (risk_id);

ALTER TABLE public.risk_questionnaire_responses ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.risk_questionnaire_responses FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.risk_questionnaire_responses TO authenticated;

CREATE POLICY own_rows ON public.risk_questionnaire_responses FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

-- Refresh only on INSERT. Each holding edit appends an owner-scoped transaction.
ALTER PUBLICATION supabase_realtime ADD TABLE public.portfolios, public.portfolio_transactions,
  public.risk_profiles, public.prediction_logs;

-- Bucket configuration is managed in config.toml. Limit paths to each JWT subject.
CREATE POLICY folio_private_read ON storage.objects FOR SELECT TO authenticated
USING (bucket_id IN ('portfolio-documents', 'investor-avatars') AND (storage.foldername(name))[1] = (select auth.uid())::text);
CREATE POLICY folio_private_insert ON storage.objects FOR INSERT TO authenticated
WITH CHECK (bucket_id IN ('portfolio-documents', 'investor-avatars') AND (storage.foldername(name))[1] = (select auth.uid())::text);
CREATE POLICY folio_private_delete ON storage.objects FOR DELETE TO authenticated
USING (bucket_id IN ('portfolio-documents', 'investor-avatars') AND (storage.foldername(name))[1] = (select auth.uid())::text);
