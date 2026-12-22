# Deployment notes

For Windows use the [Supabase setup](supabase/README.md). The CLI migration is staged for review. Do not also apply the legacy Alembic bootstrap to the same Supabase database. The FastAPI backend performs privileged SQL writes through the session pooler. Keep its password server-side and verify owner isolation before deployment.

With Docker Compose v2.24 or newer, run `docker compose build`, after configuring the containers separately for your target environment. Start with `docker compose up -d` and open http://127.0.0.1:8080. Add `--profile refresh` before up for the refresh worker. The default SQLite container uses a named volume separate from native SQLite. Trusted native artifacts are mounted read-only. Stop with `docker compose down`. Run one worker per database. PostgreSQL uses a session advisory lock, so use a direct or session-mode connection. SQLite uses a host-local port guard.

Before exposing to other users, configure HTTPS, origin restrictions, per-user distributed rate limiting, token lifecycle management, backups, monitoring and provider licensing. Check proxy client address handling. Current limits are per process and the browser keeps a bearer token in session storage. Harden script policies and review the untested hosted authentication and RLS paths. Docker configuration validation does not establish a successful deployment.
