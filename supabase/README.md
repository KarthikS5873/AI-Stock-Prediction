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

## Pending changes

The [Realtime and Storage draft](drafts/realtime_and_storage.sql) remains outside the migration queue. It proposes four Realtime sources and three object policies. The bucket and Auth settings in `config.toml` and the `portfolio-summary` Edge Function remain local.

Obtain project-owner approval before further hosted writes, including baseline pulls. Create new migrations with `npx.cmd supabase migration new NAME --workdir ..` and preview them with `npx.cmd supabase db push --remote --dry-run --workdir ..`. Review the target, SQL, config diff and functions separately. A config push can overwrite hosted settings, including redirect URLs.

## Runtime

The normal `start.cmd` defaults to SQLite. Existing SQLite accounts and data stay local. The hosted launcher can write model registry records on startup. Once the backend credentials are configured and hosted writes are approved, rebuild with `npm run build` in frontend, stop the local server and use `start-supabase.cmd` from the repository root. Run the separate refresh worker with FOLIO_SUPABASE=1 only after approving hosted cache writes.

The following integrations require their corresponding hosted services to be configured and verified.

* Supabase JS handles email registration, password sign-in and recovery. FastAPI validates ES256 access tokens against the project JWKS and checks issuer, audience, expiry and subject.
* My profile manages private JPG and PNG avatars. Portfolio stores private account-level PDF and CSV files. Paths begin with the authenticated user ID.
* Postgres Changes events invalidate portfolio, risk and prediction queries. Each holding edit appends a portfolio transaction.
* The authenticated `portfolio-summary` function calculates the largest position by cost. It uses the caller's RLS context. The stock models continue to run in Python.

## Validation

Run `npm test`, `npm run test:policies`, `npm run build` and `npm run e2e` in frontend. The policy test replays both migrations in embedded Postgres with Auth and Storage stubs. It checks the removal guard, access grants and investor isolation. It also tests the pending draft locally. Browser tests use isolated ports and simulate hosted responses. Run `../.venv/Scripts/python -m pytest -q` from backend for the SQLite tests. Hosted sign-in and callbacks still require separate verification.
