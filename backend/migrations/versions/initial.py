"""Initial Folio schema and Supabase owner read policies."""

from alembic import op

from db import Base

revision = "0001"
down_revision = None


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind)
    if bind.dialect.name != "postgresql":
        return
    op.execute(
        "ALTER TABLE investor_profiles ADD CONSTRAINT auth_owner FOREIGN KEY(id) REFERENCES auth.users(id) ON DELETE CASCADE"
    )
    for table in Base.metadata.sorted_tables:
        name = table.name
        op.execute(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {name} FROM anon, authenticated")
        if name == "local_sessions":
            continue
        if name == "investor_profiles":
            condition = "id = (select auth.uid())"
        elif "investor_id" in table.c:
            condition = "investor_id = (select auth.uid())"
        elif "portfolio_id" in table.c:
            condition = "exists(select 1 from portfolios p where p.id=portfolio_id and p.investor_id=(select auth.uid()))"
        else:
            continue
        op.execute(
            f"CREATE POLICY own_rows ON {name} FOR SELECT TO authenticated USING ({condition})"
        )
        op.execute(f"GRANT SELECT ON {name} TO authenticated")


def downgrade():
    raise RuntimeError(
        "Initial migration is intentionally irreversible. Restore a reviewed backup."
    )
