from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("ALTER TABLE documents ADD UNIQUE(tenant_id,patient_id,id)")
    op.execute("""CREATE TABLE evidence_indexes(
        tenant_id uuid NOT NULL,patient_id uuid NOT NULL,document_id uuid PRIMARY KEY,
        version int NOT NULL,profile text,status text NOT NULL DEFAULT 'queued'
        CHECK(status IN ('queued','ready','failed')), attempts int NOT NULL DEFAULT 0,
        updated_at timestamptz NOT NULL DEFAULT now(),error text,
        FOREIGN KEY(tenant_id,patient_id,document_id) REFERENCES documents(tenant_id,patient_id,id) ON DELETE CASCADE)""")
    op.execute("""INSERT INTO evidence_indexes(tenant_id,patient_id,document_id,version)
        SELECT tenant_id,patient_id,id,version FROM documents WHERE status='approved'""")
    op.execute("""CREATE FUNCTION evidence_changed() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        DELETE FROM evidence_indexes WHERE document_id=NEW.id;
        IF NEW.status='approved' THEN
            INSERT INTO evidence_indexes(tenant_id,patient_id,document_id,version)
            VALUES(NEW.tenant_id,NEW.patient_id,NEW.id,NEW.version);
        END IF;
        RETURN NEW;
    END $$""")
    op.execute("""CREATE TRIGGER approval_index AFTER INSERT OR UPDATE OF status,version,sha256 ON documents
    FOR EACH ROW EXECUTE FUNCTION evidence_changed()""")
    op.execute("""CREATE TABLE chunks(
    id uuid PRIMARY KEY,tenant_id uuid NOT NULL,patient_id uuid NOT NULL,document_id uuid NOT NULL REFERENCES evidence_indexes(document_id) ON DELETE CASCADE,
    version int NOT NULL,page int NOT NULL,ordinal int NOT NULL,start_pos int NOT NULL,end_pos int NOT NULL,
    content text NOT NULL, digest text NOT NULL,profile text NOT NULL,embedding_model text NOT NULL,
    dimensions int NOT NULL CHECK(dimensions=256),embedding vector(256) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),UNIQUE(document_id,ordinal),
    FOREIGN KEY(tenant_id,patient_id,document_id) REFERENCES documents(tenant_id,patient_id,id) ON DELETE CASCADE,
    FOREIGN KEY(tenant_id,document_id,page) REFERENCES document_pages(tenant_id,document_id,page_number) ON DELETE CASCADE)""")
    op.execute("CREATE INDEX chunks_scope ON chunks(tenant_id,patient_id,profile)")
    op.execute(
        "CREATE INDEX chunks_terms ON chunks USING gin(to_tsvector('simple',content))"
    )
    op.execute(
        "CREATE INDEX chunks_vector ON chunks USING hnsw(embedding vector_cosine_ops)"
    )
    op.execute("""CREATE FUNCTION invalidate_pages() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        DELETE FROM evidence_indexes WHERE document_id=OLD.document_id;
        RETURN OLD;
    END $$""")
    op.execute("""CREATE TRIGGER page_changed AFTER UPDATE OR DELETE ON document_pages
        FOR EACH ROW EXECUTE FUNCTION invalidate_pages()""")
    op.execute("""CREATE TABLE conversations(
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),tenant_id uuid NOT NULL,patient_id uuid NOT NULL,owner_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),archived boolean NOT NULL DEFAULT false,
    FOREIGN KEY(tenant_id,owner_id) REFERENCES memberships(tenant_id,id),
    FOREIGN KEY(tenant_id,patient_id) REFERENCES patients(tenant_id,id),
    UNIQUE(tenant_id,patient_id,id))""")
    op.execute(
        "CREATE INDEX thread_owner ON conversations(tenant_id,owner_id,patient_id,created_at)"
    )
    op.execute("""CREATE TABLE ai_turns(
    id uuid PRIMARY KEY,tenant_id uuid NOT NULL,patient_id uuid NOT NULL,conversation_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),question text NOT NULL,response jsonb NOT NULL,
    metadata jsonb NOT NULL,FOREIGN KEY(tenant_id,patient_id,conversation_id)
    REFERENCES conversations(tenant_id,patient_id,id))""")
    op.execute(
        "CREATE INDEX turn_history ON ai_turns(tenant_id,conversation_id,created_at)"
    )


def downgrade():
    raise RuntimeError("Restore a reviewed backup to preserve evidence history")
