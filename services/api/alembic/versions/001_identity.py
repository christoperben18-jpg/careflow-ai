from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""CREATE TABLE organizations (
        id uuid PRIMARY KEY, name text UNIQUE NOT NULL,
        created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    op.execute("""CREATE TABLE users (
        id uuid PRIMARY KEY, email text UNIQUE NOT NULL, password_hash text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    op.execute("""CREATE TABLE memberships (
        id uuid PRIMARY KEY, user_id uuid UNIQUE NOT NULL REFERENCES users(id),
        tenant_id uuid NOT NULL REFERENCES organizations(id),
        role text NOT NULL CHECK(role IN ('admin','viewer','reviewer')),
        created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (tenant_id,id))""")
    op.execute("""CREATE TABLE sessions (
        id uuid PRIMARY KEY, token_hash text UNIQUE NOT NULL,
        membership_id uuid NOT NULL, tenant_id uuid NOT NULL,
        created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
        expires_at timestamptz NOT NULL,
        FOREIGN KEY(tenant_id,membership_id)
        REFERENCES memberships(tenant_id,id) ON DELETE CASCADE)""")


def downgrade():
    for table in ("sessions", "memberships", "users", "organizations"):
        op.drop_table(table)
