from alembic import op

revision = "006"
down_revision = "005"


def upgrade():
    op.execute("ALTER TABLE documents DROP CONSTRAINT documents_status_check")
    op.execute("""ALTER TABLE documents ADD CONSTRAINT documents_status_check
        CHECK(status IN ('queued','processing','needs_review','approved',
        'rejected','failed','benefits_reviewed'))""")


def downgrade():
    raise RuntimeError("Restore a reviewed backup to preserve benefits review history")
