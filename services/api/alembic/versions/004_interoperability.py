from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    def create(name, fields, patient=True):
        scope = (
            "patient_id uuid NOT NULL, FOREIGN KEY(tenant_id,patient_id) REFERENCES patients(tenant_id,id),"
            if patient
            else ""
        )
        op.execute(f"""CREATE TABLE {name}(
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES organizations(id),
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(), actor_id uuid NOT NULL,
        FOREIGN KEY(tenant_id,actor_id) REFERENCES memberships(tenant_id,id),
        {scope} {fields}, UNIQUE(tenant_id,id))""")
        op.create_index(
            name + "_history",
            name,
            ["tenant_id"] + (["patient_id"] if patient else []) + ["created_at"],
        )

    create(
        "fhir_events",
        """action text NOT NULL CHECK(action IN ('import','export')),resource_type text NOT NULL,
        digest text NOT NULL,total integer NOT NULL,payload jsonb,source_id text""",
    )
    op.execute(
        "CREATE UNIQUE INDEX fhir_duplicate ON fhir_events(tenant_id,source_id) WHERE action='import'"
    )
    create(
        "summaries",
        """kind text NOT NULL, provider text NOT NULL, model text NOT NULL, latency_ms float NOT NULL,
        status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved','rejected')),
        version integer NOT NULL DEFAULT 1, seed_key text, UNIQUE(tenant_id,seed_key), UNIQUE(tenant_id,patient_id,id)""",
    )
    create(
        "summary_versions",
        """summary_id uuid NOT NULL, version integer NOT NULL, content jsonb NOT NULL,
        action text NOT NULL CHECK(action IN ('draft','edited','approved','rejected')), reason text,
        UNIQUE(summary_id,version), FOREIGN KEY(tenant_id,patient_id,summary_id) REFERENCES summaries(tenant_id,patient_id,id)""",
    )
    create(
        "evaluation_runs",
        """dataset text NOT NULL, config jsonb NOT NULL, results jsonb NOT NULL,duration_ms float NOT NULL""",
        False,
    )


def downgrade():
    raise RuntimeError("Restore a reviewed backup to retain provenance")
