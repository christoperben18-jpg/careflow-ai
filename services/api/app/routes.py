import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from pydantic import BaseModel, Field, PastDate

from app.db import engine
from app.main import Identity, current, guard
from app.workflow import audit, decide, enqueue, query, store

router = APIRouter()


class Patient(BaseModel):
    first_name: str = Field(pattern=r"^[A-Za-z][A-Za-z '-]{0,49}$")
    last_name: str = Field(pattern=r"^[A-Za-z][A-Za-z '-]{0,49}$")
    external_id: str = Field(pattern=r"^[A-Z0-9-]{3,32}$")
    birth_date: PastDate
    demographic: str | None = Field(None, max_length=60)
    contact: str | None = Field(None, pattern=r"^([\w.+-]+@example\.test)?$")
    synthetic: Literal[True]


class Decision(BaseModel):
    decision: Literal["approved", "rejected"]
    expected_version: int = Field(ge=1)
    corrected_fields: dict[int, str] = {}
    reason: str | None = Field(None, max_length=300)


class Result(BaseModel):
    id: UUID


class Collection(BaseModel):
    items: list[dict]
    total: int


class Session:
    def __init__(self, request: Request, user: Annotated[Identity, Depends(current)]):
        self.t = user.tenant_id
        self.role = user.role
        self.r = request.state.id
        self.actor = user.membership_id
        if request.method == "POST":
            guard(request)
            if user.role not in ("admin", "reviewer"):
                raise HTTPException(403, "Reviewer access required")

    def q(self, db, sql, **kw):
        return query(db, sql, t=self.t, **kw)

    def item(self, db, sql, **kw):
        row = self.q(db, sql, **kw).first()
        if not row:
            raise HTTPException(404, "Record not found")
        return row

    def log(self, db, action, p, d=None):
        audit(db, self.t, action, p, d, self.actor, self.r)


S = Annotated[Session, Depends()]


class Paging:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1, le=100000)] = 1,
        limit: Annotated[int, Query(ge=1, le=100)] = 10,
    ):
        self.offset = (page - 1) * limit
        self.limit = limit

    def get(self, s, sql, **kw):
        with engine.connect() as db:
            total = s.item(db, f"SELECT count(*) n FROM ({sql}) result", **kw).n
            rows = s.q(
                db,
                sql + " LIMIT :limit OFFSET :offset",
                **kw,
                limit=self.limit,
                offset=self.offset,
            )
            return Collection(items=[dict(r) for r in rows], total=total)


P = Annotated[Paging, Depends()]

patient = """SELECT id,external_id,first_name,last_name,birth_date,demographic,contact,created_at,updated_at FROM patients WHERE tenant_id=:t"""
docs = """SELECT d.id,d.patient_id,d.filename,d.status,d.version,d.created_at,d.bytes,d.media_type,
p.first_name||' '||p.last_name AS patient,p.external_id,
x.output_json->>'document_type' AS document_type,x.output_json->'warnings' AS warnings
FROM documents d JOIN patients p ON (p.tenant_id,p.id)=(d.tenant_id,d.patient_id)
LEFT JOIN extraction_runs x ON (x.tenant_id,x.document_id)=(d.tenant_id,d.id) WHERE d.tenant_id=:t"""
events = """SELECT a.created_at,a.action,a.target_id,a.target_type,a.patient_id,u.email AS actor,p.first_name||' '||p.last_name AS patient
FROM audit_events a LEFT JOIN memberships m ON (m.tenant_id,m.id)=(a.tenant_id,a.actor_id)
LEFT JOIN users u ON u.id=m.user_id JOIN patients p ON (p.tenant_id,p.id)=(a.tenant_id,a.patient_id) WHERE a.tenant_id=:t"""


@router.get("/patients")
def patients(
    s: S,
    paging: P,
    q: Annotated[str, Query(max_length=80)] = "",
    sort: Literal["name", "newest", "oldest"] = "name",
    pending: bool = False,
) -> Collection:
    order = {
        "name": "last_name,first_name",
        "newest": "created_at DESC",
        "oldest": "created_at",
    }[sort]
    return paging.get(
        s,
        patient
        + """ AND strpos(lower(first_name||' '||last_name||' '||external_id),lower(:q))>0
    AND (NOT :pending OR EXISTS(SELECT 1 FROM documents d WHERE d.tenant_id=:t AND d.patient_id=patients.id AND d.status='needs_review')) ORDER BY """
        + order
        + ",id",
        q=q,
        pending=pending,
    )


@router.post("/patients", status_code=201)
def create(body: Patient, s: S) -> Result:
    with engine.begin() as db:
        row = s.q(
            db,
            """INSERT INTO patients(tenant_id,external_id,first_name,last_name,birth_date,demographic,contact)
        VALUES(:t,:external_id,:first_name,:last_name,:birth_date,:demographic,:contact)
        ON CONFLICT DO NOTHING RETURNING id""",
            **body.model_dump(),
        ).first()
        if not row:
            raise HTTPException(409, "Record number already exists")
        s.log(db, "Patient added", row.id)
        return Result(id=row.id)


@router.get("/patients/{id}")
def profile(id: UUID, s: S) -> dict:
    with engine.begin() as db:
        row = s.item(db, patient + " AND id=:id", id=id)
        fields = s.q(
            db,
            "SELECT field,document_id,created_at FROM approved_fields WHERE tenant_id=:t AND patient_id=:id ORDER BY created_at DESC",
            id=id,
        ).all()
        s.log(db, "Viewed profile", id)
        return {**row, "approved": list(map(dict, fields))}


@router.get("/patients/{id}/timeline")
def timeline(id: UUID, s: S, paging: P) -> Collection:
    with engine.connect() as db:
        s.item(db, patient + " AND id=:id", id=id)
    return paging.get(
        s, events + " AND a.patient_id=:id ORDER BY a.created_at DESC", id=id
    )


@router.get("/audit-events")
def history(s: S, paging: P) -> Collection:
    if s.role != "admin":
        raise HTTPException(403, "Administrator required")
    return paging.get(s, events + " ORDER BY a.created_at DESC")


@router.get("/metrics/overview")
def overview(s: S) -> dict:
    with engine.connect() as db:
        counts = dict(
            s.item(
                db,
                """SELECT (SELECT count(*) FROM patients WHERE tenant_id=:t) patients,
        count(*) documents,count(*) FILTER(WHERE status IN ('queued','processing')) processing,
        count(*) FILTER(WHERE status='needs_review') pending,count(*) FILTER(WHERE status='approved') approved,
        (SELECT count(*) FROM jobs WHERE tenant_id=:t AND status='failed') failed FROM documents WHERE tenant_id=:t""",
            )
        )
        result = {
            "counts": counts,
            "recent": s.q(db, docs + " ORDER BY d.created_at DESC LIMIT 6").all(),
            "activity": s.q(db, events + " ORDER BY a.created_at DESC LIMIT 6").all(),
            "types": s.q(
                db,
                "SELECT coalesce(output_json->>'document_type','Unknown') label,count(*) n FROM extraction_runs WHERE tenant_id=:t GROUP BY 1 ORDER BY 2 DESC",
            ).all(),
        }

        return {
            key: value if key == "counts" else list(map(dict, value))
            for key, value in result.items()
        }


@router.post("/patients/{id}/documents", status_code=201)
def upload(
    id: UUID, s: S, file: UploadFile, synthetic: Annotated[bool, Form()]
) -> Result:
    name = file.filename or ""
    media = file.content_type
    if (
        not synthetic
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _().-]{0,119}", name)
        or ".." in name
    ):
        raise HTTPException(422, "Confirm synthetic data and use a simple filename")
    if (name.lower().split(".")[-1], media) not in [
        ("txt", "text/plain"),
        ("pdf", "application/pdf"),
    ]:
        raise HTTPException(415, "Select a TXT or PDF")
    data = file.file.read(10485761)
    if len(data) > 10485760:
        raise HTTPException(413, "Maximum file size is 10 MB")
    with engine.begin() as db:
        s.item(db, patient + " AND id=:id", id=id)
        try:
            d = enqueue(db, s.t, id, name, media, data, s.actor, s.r)
        except ValueError as exc:
            raise HTTPException(422, "Invalid file content") from exc
        if not d:
            raise HTTPException(409, "Already uploaded for this patient")
        return Result(id=d)


@router.get("/documents")
def documents(
    s: S,
    paging: P,
    patient_id: UUID | None = None,
    status: Literal[
        "",
        "queued",
        "processing",
        "needs_review",
        "failed",
        "approved",
        "rejected",
        "benefits_reviewed",
    ] = "",
) -> Collection:
    return paging.get(
        s,
        docs
        + (" AND d.patient_id=:p" if patient_id else "")
        + (" AND d.status=:state" if status else "")
        + " ORDER BY d.created_at DESC",
        p=patient_id,
        state=status,
    )


@router.get("/reviews")
def reviews(
    s: S, paging: P, status: Literal["pending", "approved", "rejected"] = "pending"
) -> Collection:
    return documents(s, paging, None, "needs_review" if status == "pending" else status)


@router.get("/documents/{id}")
@router.get("/reviews/{id}")
def detail(id: UUID, s: S) -> dict:
    with engine.begin() as db:
        row = s.item(db, docs + " AND d.id=:id", id=id)
        jobs = s.q(
            db,
            "SELECT attempt,status,created_at,started_at,finished_at,error FROM jobs WHERE tenant_id=:t AND document_id=:id ORDER BY attempt DESC",
            id=id,
        ).all()
        pages = s.q(
            db,
            "SELECT page_number,content FROM document_pages WHERE tenant_id=:t AND document_id=:id ORDER BY page_number",
            id=id,
        ).all()
        run = s.q(
            db,
            """SELECT x.id,x.provider,x.model,x.schema_version,x.prompt_version,x.latency_ms,x.created_at,x.output_json,
        r.decision,r.reason,r.corrected_json,r.created_at reviewed_at,u.email reviewer FROM extraction_runs x
        LEFT JOIN reviews r ON (r.tenant_id,r.extraction_id)=(x.tenant_id,x.id)
        LEFT JOIN memberships m ON (m.tenant_id,m.id)=(r.tenant_id,r.reviewer_id)
        LEFT JOIN users u ON u.id=m.user_id WHERE x.tenant_id=:t AND x.document_id=:id""",
            id=id,
        ).first()
        s.log(db, "Viewed document", row.patient_id, id)
        return {
            **row,
            "jobs": list(map(dict, jobs)),
            "pages": list(map(dict, pages)),
            "run": dict(run) if run else None,
        }


@router.get("/documents/{id}/pages")
def pages(id: UUID, s: S) -> list[dict]:
    return [dict(row) for row in detail(id, s)["pages"]]


@router.get("/documents/{id}/file")
def download(id: UUID, s: S):
    with engine.begin() as db:
        row = s.item(
            db,
            "SELECT patient_id,object_key,filename,media_type FROM documents WHERE tenant_id=:t AND id=:id",
            id=id,
        )
        s.log(db, "Downloaded", row.patient_id, id)
        return Response(
            store.read(s.t, row.object_key),
            media_type=row.media_type,
            headers={
                "Content-Disposition": f'attachment; filename="{row.filename}"',
                "X-Content-Type-Options": "nosniff",
            },
        )


@router.post("/documents/{id}/retry")
def retry(id: UUID, s: S) -> Result:
    with engine.begin() as db:
        row = s.item(
            db,
            "SELECT patient_id,status FROM documents WHERE tenant_id=:t AND id=:id FOR UPDATE",
            id=id,
        )
        if row.status != "failed":
            raise HTTPException(409, "Only failed jobs can be retried")
        attempt = s.item(
            db,
            "SELECT max(attempt)+1 n FROM jobs WHERE tenant_id=:t AND document_id=:id",
            id=id,
        ).n
        if attempt > 3:
            raise HTTPException(409, "Retry limit reached")
        s.q(
            db,
            "INSERT INTO jobs(tenant_id,document_id,attempt) VALUES(:t,:id,:a)",
            id=id,
            a=attempt,
        )
        s.q(
            db,
            "UPDATE documents SET status='queued' WHERE tenant_id=:t AND id=:id",
            id=id,
        )
        s.log(db, "Retry queued", row.patient_id, id)
        return Result(id=id)


@router.post("/reviews/{id}/decision")
def decision(id: UUID, s: S, body: Decision) -> Result:
    with engine.begin() as db:
        if (
            body.decision == "approved"
            and s.q(
                db,
                """SELECT 1 FROM document_pages
            WHERE tenant_id=:t AND document_id=:id
            AND content ~* '(^|\\n)Allowed treatment cost[[:space:]]*:' LIMIT 1""",
                id=id,
            ).first()
        ):
            raise HTTPException(
                409, "Review insurance values in Financial Intelligence"
            )
        decide(
            db,
            s.t,
            id,
            s.actor,
            body.decision,
            body.expected_version,
            body.corrected_fields,
            body.reason,
            s.r,
        )
    return Result(id=id)
