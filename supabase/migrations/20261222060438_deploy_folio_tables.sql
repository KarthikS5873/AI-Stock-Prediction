-- Fresh workspace only. Stop on any conflicting table. Do not also run Alembic 0001.

SET LOCAL search_path = public, pg_catalog;

CREATE TABLE public.investor_profiles (
	email VARCHAR(320) NOT NULL,
	name VARCHAR(80) NOT NULL,
	password_hash VARCHAR,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (email)
);

CREATE INDEX ix_investor_profiles_created_at ON public.investor_profiles (created_at);

ALTER TABLE public.investor_profiles ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.investor_profiles FROM PUBLIC, anon, authenticated;

ALTER TABLE public.investor_profiles ADD CONSTRAINT auth_owner FOREIGN KEY (id) REFERENCES auth.users(id) ON DELETE CASCADE;

GRANT SELECT (id, created_at, name, email) ON public.investor_profiles TO authenticated;

CREATE POLICY own_rows ON public.investor_profiles FOR SELECT TO authenticated USING (id = (select auth.uid()));

CREATE TABLE public.market_data (
	key VARCHAR NOT NULL,
	source VARCHAR NOT NULL,
	payload JSON NOT NULL,
	fetched TIMESTAMP WITH TIME ZONE NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (key)
);

CREATE INDEX ix_market_data_created_at ON public.market_data (created_at);

ALTER TABLE public.market_data ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.market_data FROM PUBLIC, anon, authenticated;

CREATE TABLE public.model_registry (
	key VARCHAR NOT NULL,
	source VARCHAR NOT NULL,
	payload JSON NOT NULL,
	fetched TIMESTAMP WITH TIME ZONE NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (key)
);

CREATE INDEX ix_model_registry_created_at ON public.model_registry (created_at);

ALTER TABLE public.model_registry ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.model_registry FROM PUBLIC, anon, authenticated;

CREATE TABLE public.mutual_fund_data (
	key VARCHAR NOT NULL,
	source VARCHAR NOT NULL,
	payload JSON NOT NULL,
	fetched TIMESTAMP WITH TIME ZONE NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (key)
);

CREATE INDEX ix_mutual_fund_data_created_at ON public.mutual_fund_data (created_at);

ALTER TABLE public.mutual_fund_data ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.mutual_fund_data FROM PUBLIC, anon, authenticated;

CREATE TABLE public.news_data (
	key VARCHAR NOT NULL,
	source VARCHAR NOT NULL,
	payload JSON NOT NULL,
	fetched TIMESTAMP WITH TIME ZONE NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (key)
);

CREATE INDEX ix_news_data_created_at ON public.news_data (created_at);

ALTER TABLE public.news_data ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.news_data FROM PUBLIC, anon, authenticated;

CREATE TABLE public.local_sessions (
	digest VARCHAR NOT NULL,
	expires TIMESTAMP WITH TIME ZONE NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (digest),
	FOREIGN KEY(investor_id) REFERENCES public.investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_local_sessions_created_at ON public.local_sessions (created_at);

CREATE INDEX ix_local_sessions_investor_id ON public.local_sessions (investor_id);

ALTER TABLE public.local_sessions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.local_sessions FROM PUBLIC, anon, authenticated;

CREATE TABLE public.portfolios (
	name VARCHAR NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (investor_id, name),
	FOREIGN KEY(investor_id) REFERENCES public.investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_portfolios_created_at ON public.portfolios (created_at);

CREATE INDEX ix_portfolios_investor_id ON public.portfolios (investor_id);

ALTER TABLE public.portfolios ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.portfolios FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.portfolios TO authenticated;

CREATE POLICY own_rows ON public.portfolios FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

CREATE TABLE public.prediction_logs (
	symbol VARCHAR NOT NULL,
	result JSON NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(investor_id) REFERENCES public.investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_prediction_logs_created_at ON public.prediction_logs (created_at);

CREATE INDEX ix_prediction_logs_investor_id ON public.prediction_logs (investor_id);

CREATE INDEX ix_prediction_logs_symbol ON public.prediction_logs (symbol);

ALTER TABLE public.prediction_logs ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.prediction_logs FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.prediction_logs TO authenticated;

CREATE POLICY own_rows ON public.prediction_logs FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

CREATE TABLE public.risk_profiles (
	score INTEGER NOT NULL,
	category VARCHAR NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(investor_id) REFERENCES public.investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_risk_profiles_created_at ON public.risk_profiles (created_at);

CREATE INDEX ix_risk_profiles_investor_id ON public.risk_profiles (investor_id);

ALTER TABLE public.risk_profiles ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.risk_profiles FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.risk_profiles TO authenticated;

CREATE POLICY own_rows ON public.risk_profiles FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

CREATE TABLE public.watchlists (
	symbol VARCHAR NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (investor_id, symbol),
	FOREIGN KEY(investor_id) REFERENCES public.investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_watchlists_created_at ON public.watchlists (created_at);

CREATE INDEX ix_watchlists_investor_id ON public.watchlists (investor_id);

ALTER TABLE public.watchlists ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.watchlists FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.watchlists TO authenticated;

CREATE POLICY own_rows ON public.watchlists FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

CREATE TABLE public.portfolio_holdings (
	portfolio_id UUID NOT NULL,
	symbol VARCHAR NOT NULL,
	quantity FLOAT NOT NULL,
	cost FLOAT NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (portfolio_id, symbol),
	FOREIGN KEY(portfolio_id) REFERENCES public.portfolios (id) ON DELETE CASCADE
);

CREATE INDEX ix_portfolio_holdings_created_at ON public.portfolio_holdings (created_at);

CREATE INDEX ix_portfolio_holdings_portfolio_id ON public.portfolio_holdings (portfolio_id);

ALTER TABLE public.portfolio_holdings ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.portfolio_holdings FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.portfolio_holdings TO authenticated;

CREATE POLICY own_rows ON public.portfolio_holdings FOR SELECT TO authenticated USING (exists (select 1 from public.portfolios p where p.id = portfolio_holdings.portfolio_id and p.investor_id = (select auth.uid())));

CREATE TABLE public.portfolio_transactions (
	action VARCHAR NOT NULL,
	portfolio_id UUID NOT NULL,
	symbol VARCHAR NOT NULL,
	quantity FLOAT NOT NULL,
	cost FLOAT NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(portfolio_id) REFERENCES public.portfolios (id) ON DELETE CASCADE
);

CREATE INDEX ix_portfolio_transactions_created_at ON public.portfolio_transactions (created_at);

CREATE INDEX ix_portfolio_transactions_portfolio_id ON public.portfolio_transactions (portfolio_id);

ALTER TABLE public.portfolio_transactions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.portfolio_transactions FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.portfolio_transactions TO authenticated;

CREATE POLICY own_rows ON public.portfolio_transactions FOR SELECT TO authenticated USING (exists (select 1 from public.portfolios p where p.id = portfolio_transactions.portfolio_id and p.investor_id = (select auth.uid())));

CREATE TABLE public.risk_questionnaire_responses (
	risk_id UUID NOT NULL,
	answers JSON NOT NULL,
	investor_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(risk_id) REFERENCES public.risk_profiles (id),
	FOREIGN KEY(investor_id) REFERENCES public.investor_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_risk_questionnaire_responses_created_at ON public.risk_questionnaire_responses (created_at);

CREATE INDEX ix_risk_questionnaire_responses_investor_id ON public.risk_questionnaire_responses (investor_id);

CREATE INDEX ix_risk_questionnaire_responses_risk_id ON public.risk_questionnaire_responses (risk_id);

ALTER TABLE public.risk_questionnaire_responses ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.risk_questionnaire_responses FROM PUBLIC, anon, authenticated;

GRANT SELECT ON public.risk_questionnaire_responses TO authenticated;

CREATE POLICY own_rows ON public.risk_questionnaire_responses FOR SELECT TO authenticated USING (investor_id = (select auth.uid()));

-- Only remove the disposable verification row, without cascading to dependent objects.
DO $guard$
BEGIN
  LOCK TABLE public.todos IN ACCESS EXCLUSIVE MODE;
  IF (SELECT count(*) FROM public.todos) <> 1
     OR NOT EXISTS (SELECT FROM public.todos WHERE title = 'Folio connection verified')
     OR (SELECT count(*) FROM information_schema.columns
         WHERE table_schema = 'public' AND table_name = 'todos') <> 1 THEN
    RAISE EXCEPTION 'Verification table changed. Review before removal.';
  END IF;
  DROP TABLE public.todos RESTRICT;
END;
$guard$;
