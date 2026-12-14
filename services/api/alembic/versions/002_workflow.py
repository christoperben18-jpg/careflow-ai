from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    def table(name, fields):
        op.execute(f"""CREATE TABLE {name} (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id uuid NOT NULL REFERENCES organizations(id),
        created_at timestamptz NOT NULL DEFAULT now(),
        {fields}, UNIQUE(tenant_id,id))""")

    table(
        "patients",
        """external_id text NOT NULL, first_name text NOT NULL,last_name text NOT NULL,
    birth_date date NOT NULL, demographic text, contact text, updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(tenant_id,external_id)""",
    )
    table(
        "documents",
        """patient_id uuid NOT NULL, filename text NOT NULL, media_type text NOT NULL,
    object_key uuid NOT NULL, sha256 text NOT NULL, bytes integer NOT NULL CHECK(bytes BETWEEN 1 AND 10485760),
    status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','processing','needs_review','approved','rejected','failed')),
    version integer NOT NULL DEFAULT 1,
    FOREIGN KEY(tenant_id,patient_id) REFERENCES patients(tenant_id,id),
    UNIQUE(tenant_id,patient_id,sha256)""",
    )
    doc = "FOREIGN KEY(tenant_id,document_id) REFERENCES documents(tenant_id,id)"
    table(
        "jobs",
        f"""document_id uuid NOT NULL, attempt int NOT NULL CHECK(attempt BETWEEN 1 AND 3),
    status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','processing','completed','failed')),
    started_at timestamptz, finished_at timestamptz, error text,
    UNIQUE(tenant_id,document_id,attempt),{doc}""",
    )
    table(
        "document_pages",
        f"""document_id uuid NOT NULL,page_number int NOT NULL,content text NOT NULL,
    UNIQUE(tenant_id,document_id,page_number),{doc}""",
    )
    table(
        "extraction_runs",
        f"""document_id uuid NOT NULL UNIQUE, provider text NOT NULL, model text NOT NULL,
    schema_version int NOT NULL,prompt_version text NOT NULL,latency_ms int NOT NULL,output_json jsonb NOT NULL,{doc}""",
    )
    table(
        "reviews",
        """extraction_id uuid NOT NULL UNIQUE, reviewer_id uuid NOT NULL, decision text NOT NULL
    CHECK(decision IN ('approved','rejected')),corrected_json jsonb NOT NULL,reason text,
    FOREIGN KEY(tenant_id,extraction_id) REFERENCES extraction_runs(tenant_id,id),
    FOREIGN KEY(tenant_id,reviewer_id) REFERENCES memberships(tenant_id,id)""",
    )
    table(
        "audit_events",
        """actor_id uuid, action text NOT NULL, target_type text NOT NULL,target_id uuid NOT NULL,
    request_id uuid NOT NULL, patient_id uuid,
    FOREIGN KEY(tenant_id,actor_id) REFERENCES memberships(tenant_id,id),
    FOREIGN KEY(tenant_id,patient_id) REFERENCES patients(tenant_id,id)""",
    )
    for name, cols in [
        ("patients", "tenant_id,last_name"),
        ("documents", "tenant_id,patient_id,created_at"),
        ("documents", "tenant_id,status"),
        ("jobs", "status,created_at"),
        ("audit_events", "tenant_id,patient_id,created_at"),
    ]:
        op.create_index(
            "ix_" + name + "_" + cols.replace(",", "_"), name, cols.split(",")
        )
    op.execute("""CREATE VIEW approved_fields AS
    SELECT d.tenant_id,d.patient_id,d.id document_id,x.id extraction_id,r.created_at,field
    FROM reviews r JOIN extraction_runs x ON (x.tenant_id,x.id)=(r.tenant_id,r.extraction_id)
    JOIN documents d ON (d.tenant_id,d.id)=(x.tenant_id,x.document_id)
    CROSS JOIN LATERAL jsonb_array_elements(r.corrected_json->'fields') field
    WHERE r.decision='approved' AND d.status='approved'""")
    for name, kind in [
        ("observations", "observation"),
        ("encounters", "encounter"),
        ("medications", "medication"),
    ]:
        op.execute(
            f"CREATE VIEW {name} AS SELECT * FROM approved_fields WHERE field->>'kind'='{kind}'"
        )


def downgrade():
    raise RuntimeError(
        "Restore a reviewed backup to avoid losing clinical workflow history"
    )
