import json
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import engine
from app.models import settings
from app.rag import Answer, Question, run
from app.retrieval import source, valid
from app.routes import S

router = APIRouter()


class New(BaseModel):
    patient_id: UUID


def patient(db, s, p):
    s.item(db, "SELECT id FROM patients WHERE tenant_id=:t AND id=:p", p=p)


def create(db, s, p):
    return s.item(
        db,
        "INSERT INTO conversations(tenant_id,patient_id,owner_id) VALUES(:t,:p,:owner) RETURNING id",
        p=p,
        owner=s.actor,
    ).id


def thread(db, s, key):
    return s.item(
        db,
        """SELECT patient_id FROM conversations WHERE tenant_id=:t AND owner_id=:owner
    AND id=:key AND NOT archived FOR UPDATE""",
        owner=s.actor,
        key=key,
    ).patient_id


@router.post("/assistant/conversations", status_code=201)
def new(body: New, s: S):
    with engine.begin() as db:
        patient(db, s, body.patient_id)
        return {"id": create(db, s, body.patient_id)}


@router.get("/assistant/conversations")
def threads(patient_id: UUID, s: S):
    with engine.connect() as db:
        patient(db, s, patient_id)
        rows = s.q(
            db,
            """SELECT id,created_at,(SELECT left(question,60) FROM ai_turns WHERE conversation_id=c.id
        AND tenant_id=:t ORDER BY created_at LIMIT 1) title FROM conversations c
        WHERE tenant_id=:t AND patient_id=:p AND owner_id=:owner AND NOT archived ORDER BY created_at DESC LIMIT 50""",
            p=patient_id,
            owner=s.actor,
        )
        cfg = settings()
        stats = s.item(
            db,
            """SELECT count(*) total,count(*) FILTER(WHERE status='ready' AND profile=:profile) ready,
        count(*) FILTER(WHERE status='failed') failed FROM evidence_indexes WHERE tenant_id=:t AND patient_id=:p""",
            p=patient_id,
            profile=cfg.profile,
        )
        return {
            "items": [dict(r) for r in rows],
            "index": dict(stats),
            "mode": cfg.mode,
            "model": cfg.model,
        }


@router.get("/assistant/conversations/{key}")
def history(key: UUID, s: S):
    with engine.begin() as db:
        p = thread(db, s, key)
        rows = s.q(
            db,
            """SELECT question,response,created_at FROM ai_turns WHERE tenant_id=:t AND conversation_id=:key
        AND patient_id=:p ORDER BY created_at DESC LIMIT 20""",
            p=p,
            key=key,
        ).all()
        items = []
        cfg = settings()
        for row in reversed(rows):
            response = Answer.model_validate(row.response)
            if any(
                not valid(db, s.t, p, cfg, c, {c.chunk_id}) for c in response.citations
            ):
                response = Answer(
                    request_id=response.request_id,
                    conversation_id=key,
                    mode=response.mode,
                    model=response.model,
                    answer="Evidence changed or is unavailable. Ask again.",
                    reason="stale",
                )
            items.append(
                {
                    "question": row.question,
                    "response": response,
                    "created_at": row.created_at,
                }
            )
        return {"patient_id": p, "items": items}


@router.post("/assistant/conversations/{key}/archive")
def archive(key: UUID, s: S):
    with engine.begin() as db:
        p = thread(db, s, key)
        s.q(
            db,
            "UPDATE conversations SET archived=true WHERE tenant_id=:t AND id=:key AND owner_id=:owner",
            key=key,
            owner=s.actor,
        )
        s.log(db, "Archived conversation", p)
        return {"archived": True}


@router.post("/assistant/query")
def ask(body: Question, s: S) -> Answer:
    with engine.begin() as db:
        p = body.patient_id
        patient(db, s, p)
        s.q(
            db,
            "SELECT pg_advisory_xact_lock(hashtext(CAST(:actor AS text)))",
            actor=s.actor,
        )
        if (
            s.item(
                db,
                """SELECT count(*) n FROM ai_turns a JOIN conversations c ON c.id=a.conversation_id
        WHERE a.tenant_id=:t AND c.owner_id=:owner AND a.created_at>now()-interval '1 minute'""",
                owner=s.actor,
            ).n
            >= 30
        ):
            raise HTTPException(429, "Wait a minute before asking again")
        if body.conversation_id is None:
            body.conversation_id = create(db, s, p)
        if thread(db, s, body.conversation_id) != p:
            raise HTTPException(404, "Conversation not found")
        prev = s.q(
            db,
            """SELECT response FROM ai_turns WHERE tenant_id=:t AND patient_id=:p AND conversation_id=:key
        ORDER BY created_at DESC LIMIT 1""",
            p=p,
            key=body.conversation_id,
        ).first()
        result, meta = run(
            db,
            s.t,
            body,
            settings(),
            s.r,
            Answer.model_validate(prev.response) if prev else None,
        )
        s.q(
            db,
            """INSERT INTO ai_turns(id,tenant_id,patient_id,conversation_id,question,response,metadata)
        VALUES(:id,:t,:p,:key,:q,CAST(:response AS jsonb),CAST(:meta AS jsonb))""",
            id=s.r,
            p=p,
            key=body.conversation_id,
            q=body.question,
            response=result.model_dump_json(),
            meta=json.dumps(meta),
        )
        s.log(db, "Assistant " + result.status.replace("_", " "), p)
        return result


@router.get("/assistant/evidence/{key}")
def evidence(key: UUID, patient_id: UUID, s: S):
    with engine.begin() as db:
        row = source(db, s.t, patient_id, settings(), key)
        if not row:
            raise HTTPException(404, "Evidence unavailable")
        s.log(db, "Opened evidence", patient_id, row.document_id)
        return {
            "document_id": row.document_id,
            "filename": row.filename,
            "page": row.page,
            "start": row.start_pos,
            "content": row.content,
        }


@router.get("/documents/{key}/index")
def status(key: UUID, s: S):
    with engine.connect() as db:
        return dict(
            s.item(
                db,
                """SELECT d.id,d.status document_status,coalesce(i.status,'ineligible') status,
            i.attempts,i.profile,i.error,i.updated_at FROM documents d LEFT JOIN evidence_indexes i ON i.document_id=d.id
            WHERE d.tenant_id=:t AND d.id=:key""",
                key=key,
            )
        )


@router.post("/documents/{key}/reindex")
def reindex(key: UUID, s: S):
    if s.role != "admin":
        raise HTTPException(403, "Admin required")
    with engine.begin() as db:
        row = s.item(
            db,
            "SELECT patient_id,status,version FROM documents WHERE tenant_id=:t AND id=:key FOR UPDATE",
            key=key,
        )
        if row.status != "approved":
            raise HTTPException(409, "Only approved documents are eligible")
        s.q(
            db,
            """INSERT INTO evidence_indexes(tenant_id,patient_id,document_id,version) VALUES(:t,:p,:key,:v)
        ON CONFLICT(document_id) DO UPDATE SET status='queued',attempts=0,error=NULL,updated_at=now()""",
            key=key,
            p=row.patient_id,
            v=row.version,
        )
        s.log(db, "Reindex requested", row.patient_id, key)
        return {"status": "queued"}


@router.get("/assistant/operations")
def operations(s: S):
    if s.role != "admin":
        raise HTTPException(403, "Admin required")
    with engine.connect() as db:
        return [
            dict(row)
            for row in s.q(
                db,
                "SELECT id,metadata-'chunks' AS metrics,jsonb_array_length(metadata->'chunks') AS retrieved,created_at FROM ai_turns WHERE tenant_id=:t ORDER BY created_at DESC LIMIT 50",
            )
        ]
