# Development notes

Keep the public API under /api/v1. Scope every personal query by the authenticated investor, including parent portfolio checks. Test SQLite and review Supabase RLS changes separately. Keep financial fixtures inside tests. Never fill an unavailable market observation with an estimate. Preserve dated index membership and chronological holdouts. Fit transformations using training observations only.

Run the test and build commands in README.md. Keep credentials, databases, cache files, large bundles, test screenshots and personal data out of Git. This local delivery requires the user's approval before any push.
