# Folio India on Supabase

Target project `liwrajbaozogckunvdjd`. The Node package and CLI are in `frontend`. Supabase configuration, functions and migration drafts live at the repository root under `supabase`. Use PowerShell in `frontend` for the CLI commands below.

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

## Review gates

* If public tables exist, read up to three visible values from an approved nonsensitive column with `node --env-file=.env.local check-supabase.mjs TABLE COLUMN`. The check prints only counts. Leave the schema and migration history unchanged. Baseline pulls require separate permission.
* If empty, obtain permission for a dedicated migration that creates a public-read todos table with a single test title, RLS enabled and no anonymous writes. Verify with `node --env-file=.env.local check-supabase.mjs todos title`, then ask whether to keep or drop it. The application draft stays outside the migration queue.
* The fresh-install draft in `drafts/` was created with `supabase migration new`. Compare it with the actual schema before promoting it into `migrations/`. It defines 13 tables, owner-scoped reads, private Storage policies and four Realtime sources. Only authenticated users can read their own application rows. FastAPI writes through a privileged database connection and must enforce investor ownership independently.
* Review the target, SQL, config diff and function separately. Obtain project-owner approval before any hosted writes. Preview a promoted migration with `npx.cmd supabase db push --remote --dry-run --workdir ..` before applying it. Never run the old Alembic bootstrap alongside this migration. Config pushes can overwrite hosted settings, including redirect URLs. Review the full diff against existing settings before publishing. No deployment runs automatically.

## Runtime

The normal `start.cmd` uses the existing configuration, which defaults to SQLite. After hosted approval, setup and verification, rebuild with `npm run build` in frontend. Stop the local server and use `start-supabase.cmd` from the repository root. The hosted launcher can write model registry records on startup. Existing SQLite accounts and data are not copied. Run the separate refresh worker with FOLIO_SUPABASE=1 only after approving hosted cache writes.

* Supabase JS handles email registration, password sign-in and recovery. FastAPI validates ES256 access tokens against the project JWKS and checks issuer, audience, expiry and subject.
* My profile manages private JPG and PNG avatars. Portfolio stores private account-level PDF and CSV files. Paths begin with the authenticated user ID.
* Postgres Changes events invalidate portfolio, risk and prediction queries. Each holding edit appends a portfolio transaction.
* The authenticated `portfolio-summary` function calculates the largest position by cost. It uses the caller's RLS context. The stock models continue to run in Python.

## Validation

Run `npm test`, `npm run test:policies`, `npm run build` and `npm run e2e` in frontend. The policy test runs the draft in embedded Postgres with Auth and Storage stubs. The browser test uses simulated hosted responses and isolated ports. Run `../.venv/Scripts/python -m pytest -q` from backend. These checks do not establish that hosted policies, credentials or callbacks are configured.
