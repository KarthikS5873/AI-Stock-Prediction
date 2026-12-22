# Folio India on Supabase

Target project `liwrajbaozogckunvdjd`. The Node package and CLI are in `frontend`. Supabase configuration, functions, migrations and drafts live at the repository root under `supabase`. Use PowerShell in `frontend` for the CLI commands below.

## Local setup and account access

1. Install the frontend dependencies with `npm ci`. Install Python dependencies from `backend/ml.txt` as in the root README.
2. Log in yourself with `npx.cmd supabase login`. Do not send the access token or verification code through chat. The separately installed Supabase plugin loads after restarting Codex or VS Code and may open a browser for MCP sign-in.
3. Link the local checkout with `npx.cmd supabase link --project-ref liwrajbaozogckunvdjd --workdir ..`. Confirm the target and inspect the public tables read-only before proposing changes.

```powershell
npx.cmd supabase db query --remote --read-only --workdir .. "select table_schema,table_name from information_schema.tables where table_schema='public' order by table_name"
```

## Configuration

The session pooler uses TLS with `verify-full`. The backend includes [Supabase's public root certificate](https://supabase-downloads.s3-ap-southeast-1.amazonaws.com/prod/ssl/prod-ca-2021.crt) in `backend/certs`. This CA applies only to the app's database connection. Review [Supabase's SSL guidance](https://supabase.com/docs/guides/platform/ssl-enforcement) and update the certificate when the CA rotates or before it expires in April 2031.

`frontend/.env.local` contains VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY. These two values are public and built into the browser bundle by Vite. Never put a password or service role key in Vite configuration.

`backend/.env.supabase` contains SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, SUPABASE_JWKS_URL, SUPABASE_DB_HOST, SUPABASE_DB_USER and SUPABASE_DB_PASSWORD. Use the supplied IPv4 session pooler on port 5432. The user enters the raw password directly in this ignored file. Quote special characters. The app constructs a SQLAlchemy URL and requires TLS with certificate verification. Environment templates for a fresh checkout are below.

```dotenv
# frontend/.env.local
VITE_SUPABASE_URL=https://liwrajbaozogckunvdjd.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=
```

```dotenv
# backend/.env.supabase
SUPABASE_URL=https://liwrajbaozogckunvdjd.supabase.co
SUPABASE_PUBLISHABLE_KEY=
SUPABASE_JWKS_URL=https://liwrajbaozogckunvdjd.supabase.co/auth/v1/.well-known/jwks.json
SUPABASE_DB_HOST=aws-0-eu-west-1.pooler.supabase.com
SUPABASE_DB_USER=postgres.liwrajbaozogckunvdjd
SUPABASE_DB_PASSWORD=
```

## Hosted database

The project applied `20261222060043_verify_folio_connection` for the temporary read test, followed by [20261222060438_deploy_folio_tables](migrations/20261222060438_deploy_folio_tables.sql). The second migration checks the test row before dropping `public.todos`. Keep both files in migration history. Do not run the legacy Alembic bootstrap on this project.

Read-only inspection confirmed RLS on all [13 application tables](../DATABASE_SCHEMA.md). Authenticated users can read their own rows in eight tables. Holdings and transactions check ownership through the parent portfolio. Password hashes, local sessions, caches and the model registry are inaccessible to clients. Anonymous users cannot read application rows. Neither client role has direct write permissions. FastAPI uses a privileged database connection and must enforce investor ownership on each request.

## Hosted services

The [Realtime and Storage migration](migrations/20261222101122_enable_portfolio_realtime_and_storage.sql) adds four Realtime tables and three object policies. The hosted project uses the Auth redirects and two private buckets in `config.toml`. The site URL is `http://127.0.0.1:8000`. Use the same origin throughout recovery. Email confirmation is enabled. The deployed `portfolio-summary` Edge Function requires a user JWT.

For an approved deployment from `frontend`, preview configuration with `npx.cmd supabase config diff --workdir ..`. Push reviewed settings with `npx.cmd supabase config push --yes --workdir ..`. Provision the declared buckets separately with `npx.cmd supabase seed buckets --remote --yes --workdir ..`. Deploy only the named function with `npx.cmd supabase functions deploy portfolio-summary --yes --use-api --workdir ..`.

Obtain project-owner approval before further hosted writes, including baseline pulls. Create new migrations with `npx.cmd supabase migration new NAME --workdir ..` and preview them with `npx.cmd supabase db push --remote --dry-run --workdir ..`. Review the target, SQL, config diff and functions separately. A config push can overwrite hosted settings, including redirect URLs.

## Runtime

Build with `npm run build` in frontend. From the repository root run `start.cmd` or `start-supabase.cmd`. Both select Supabase, register new model descriptions and refresh public market data. Trained model binaries stay on disk. `start-local.cmd` selects SQLite. Local accounts and portfolios stay separate. Inspect `/api/v1/health` for the selected database, authentication mode and loaded bundle count.

The following integrations require their corresponding hosted services to be configured and verified.

* Supabase JS handles email registration, password sign-in and recovery. FastAPI validates ES256 access tokens against the project JWKS and checks issuer, audience, expiry and subject.
* My profile manages private JPG and PNG avatars. Portfolio stores private account-level PDF and CSV files. Paths begin with the authenticated user ID.
* Postgres Changes events invalidate portfolio, risk and prediction queries. Each holding edit appends a portfolio transaction.
* The authenticated `portfolio-summary` function calculates the largest position by cost. It uses the caller's RLS context. The stock models continue to run in Python.

## Validation

Run `npm test`, `npm run test:policies`, `npm run build` and `npm run e2e` in frontend. The policy test replays all three migrations in embedded Postgres with Auth and Storage stubs. It checks the removal guard, access grants, investor isolation, publication membership and private file access. Browser tests use isolated ports and simulate hosted responses. Run `../.venv/Scripts/python -m pytest -q` from backend for the SQLite tests.

With explicit permission for temporary hosted data, start the hosted app and add a fresh `SUPABASE_SECRET_KEY` to the ignored backend configuration for the test only. From frontend run `node --env-file=../backend/.env.supabase test-hosted.mjs --temporary-account`. This creates a confirmed temporary user, checks a portfolio event, an Edge Function response, a private CSV round trip and two model families. Cleanup removes the upload and the temporary account with its dependent rows. Check cleanup if interrupted. Remove the test key afterward. This test does not exercise email delivery.
