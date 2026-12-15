from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.execute("""CREATE TABLE benefit_reviews(
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id uuid NOT NULL,
        patient_id uuid NOT NULL,
        document_id uuid NOT NULL,
        reviewer_id uuid NOT NULL,
        version integer NOT NULL DEFAULT 1,
        values_json jsonb NOT NULL,
        source_json jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        UNIQUE(tenant_id,document_id),
        FOREIGN KEY(tenant_id,patient_id) REFERENCES patients(tenant_id,id),
        FOREIGN KEY(tenant_id,patient_id,document_id) REFERENCES documents(tenant_id,patient_id,id),
        FOREIGN KEY(tenant_id,reviewer_id) REFERENCES memberships(tenant_id,id)
    )""")
    op.create_index(
        "benefit_reviews_patient", "benefit_reviews", ["tenant_id", "patient_id"]
    )


def downgrade():
    raise RuntimeError("Restore a reviewed backup to preserve benefit provenance")
