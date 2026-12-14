import time
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import engine
from app.rag import danger
from app.routes import S, patient
from app.workflow import query

router = APIRouter()
Kind = Literal[
    "record", "encounter", "document", "medication", "laboratory", "follow-up", "SOAP"
]


class Generate(BaseModel):
    kind: Kind = "record"
    document_id: UUID | None = None


class Line(BaseModel):
    section: str
    document_id: UUID
    filename: str
    page: int
    quote: str
    when: str | None
    value: str
    field: str
    position: int


class Content(BaseModel):
    lines: list[Line] = Field(min_length=1)
    missing: list[str]
    conflicts: list[str]


class Review(BaseModel):
    expected_version: int = Field(ge=1)
    action: Literal["edited", "approved", "rejected"]
    positions: list[int] | None = None
    reason: str | None = Field(None, max_length=300)


sections = {
    "encounter": "Encounters",
    "observation": "Observations",
    "condition": "Documented conditions",
    "allergy": "Allergies",
    "medication": "Medications",
    "follow-up": "Follow-up",
}
soap = ["Subjective", "Objective", "Assessment", "Plan"]


def compose(lines, kind):
    groups = {}
    for line in lines:
        if line.when:
            key = f"{line.field} on {line.when}"
            groups.setdefault(key, set()).add(line.value)
    expected = soap if kind == "SOAP" else list(sections.values())
    return Content(
        lines=lines,
        missing=[x for x in expected if x not in {r.section for r in lines}]
        if kind in ("record", "SOAP", "document")
        else [],
        conflicts=[key for key, values in groups.items() if len(values) > 1],
    )


def draft(db, t, p, body):
    if body.kind == "document" and not body.document_id:
        raise HTTPException(422, "Select an approved document")
    rows = query(
        db,
        """SELECT d.id,d.filename,r.corrected_json,dp.page_number,dp.content FROM documents d
    JOIN document_pages dp ON (dp.tenant_id,dp.document_id)=(d.tenant_id,d.id)
    JOIN extraction_runs x ON (x.tenant_id,x.document_id)=(d.tenant_id,d.id)
    JOIN reviews r ON (r.tenant_id,r.extraction_id)=(x.tenant_id,x.id)
    WHERE d.tenant_id=:t AND d.patient_id=:p AND d.status='approved' AND r.decision='approved'
    AND (CAST(:d AS uuid) IS NULL OR d.id=:d) ORDER BY r.corrected_json->>'document_date' DESC NULLS LAST,d.id,dp.page_number""",
        t=t,
        p=p,
        d=body.document_id,
    ).all()
    if body.document_id and not rows:
        raise HTTPException(404, "Approved document not found")
    lines = []
    seen = set()
    for row in rows:
        fields = row.corrected_json["fields"]
        when = row.corrected_json.get("document_date")
        for fact in fields:
            k = fact["kind"]
            if (
                k not in sections
                or fact["page"] != row.page_number
                or danger.search(fact["quote"])
            ):
                continue
            if fact["quote"] not in row.content:
                raise HTTPException(409, "Source changed")
            section = sections[k]
            if body.kind == "SOAP":
                if k not in ("observation", "encounter"):
                    continue
                section = "Objective"
            elif body.kind == "laboratory":
                if (
                    k != "observation"
                    or row.corrected_json.get("document_type") != "Laboratory report"
                ):
                    continue
            elif body.kind not in ("document", "record") and k != body.kind:
                continue
            key = (when, fact["quote"])
            if key in seen:
                continue
            seen.add(key)
            lines.append(
                Line(
                    section=section,
                    document_id=row.id,
                    filename=row.filename,
                    page=row.page_number,
                    quote=fact["quote"],
                    when=when,
                    value=fact["value"] + " " + (fact["unit"] or ""),
                    field=fact["name"],
                    position=len(lines),
                )
            )
    if not lines:
        raise HTTPException(422, "No matching approved evidence")
    return compose(lines, body.kind)


def save(db, t, p, actor, kind, content, latency, seed=None):
    row = query(
        db,
        """INSERT INTO summaries(tenant_id,patient_id,actor_id,kind,provider,model,latency_ms,seed_key)
    VALUES(:t,:p,:actor,:kind,'offline','extractive-summary-v1',:ms,:seed)
    ON CONFLICT DO NOTHING RETURNING id""",
        t=t,
        p=p,
        actor=actor,
        kind=kind,
        ms=latency,
        seed=seed,
    ).first()
    if row:
        version(db, t, p, actor, row.id, 1, content, "draft", None)
        return row.id
    return None


def version(db, t, p, actor, key, n, content, action, reason):
    query(
        db,
        """INSERT INTO summary_versions(tenant_id,patient_id,actor_id,summary_id,version,content,action,reason)
    VALUES(:t,:p,:a,:id,:n,CAST(:content AS jsonb),:action,:reason)""",
        t=t,
        p=p,
        a=actor,
        id=key,
        n=n,
        content=content.model_dump_json(),
        action=action,
        reason=reason,
    )


@router.post("/patients/{p}/summary", status_code=201)
def generate(p: UUID, body: Generate, s: S):
    start = time.perf_counter()
    with engine.begin() as db:
        s.item(db, patient + " AND id=:p", p=p)
        content = draft(db, s.t, p, body)
        key = save(
            db,
            s.t,
            p,
            s.actor,
            body.kind,
            content,
            round((time.perf_counter() - start) * 1000, 2),
        )
        s.log(db, "Generated summary", p)
        return {"id": key}


@router.get("/patients/{p}/summaries")
def summaries(p: UUID, s: S):
    with engine.connect() as db:
        s.item(db, patient + " AND id=:p", p=p)
        return [
            dict(r)
            for r in s.q(
                db,
                "SELECT id,kind,status,created_at,version FROM summaries WHERE tenant_id=:t AND patient_id=:p ORDER BY created_at DESC LIMIT 100",
                p=p,
            )
        ]


def load(db, s, key):
    row = s.item(
        db, "SELECT * FROM summaries WHERE tenant_id=:t AND id=:id FOR UPDATE", id=key
    )
    history = s.q(
        db,
        """SELECT v.version,v.content,v.action,v.reason,v.created_at,u.email actor FROM summary_versions v
    JOIN memberships m ON (m.tenant_id,m.id)=(v.tenant_id,v.actor_id) JOIN users u ON u.id=m.user_id
    WHERE v.tenant_id=:t AND v.summary_id=:id ORDER BY v.version DESC""",
        id=key,
    ).all()
    original = Content.model_validate(history[-1].content)
    pages = {
        (r.document_id, r.page_number): r.content
        for r in s.q(
            db,
            """SELECT dp.document_id,dp.page_number,dp.content FROM document_pages dp
    JOIN documents d ON (d.tenant_id,d.id)=(dp.tenant_id,dp.document_id)
    WHERE d.tenant_id=:t AND d.patient_id=:p AND d.status='approved' AND d.id=ANY(:docs)""",
            p=row.patient_id,
            docs=list({x.document_id for x in original.lines}),
        )
    }
    if any(
        x.quote not in pages.get((x.document_id, x.page), "") for x in original.lines
    ):
        raise HTTPException(409, "Evidence no longer available")
    return row, history, original


@router.get("/summaries/{key}")
def detail(key: UUID, s: S):
    with engine.begin() as db:
        row, history, _ = load(db, s, key)
        s.log(db, "Viewed summary", row.patient_id)
        return {**row, "versions": [dict(r) for r in history]}


@router.post("/summaries/{key}/review")
def review(key: UUID, body: Review, s: S):
    with engine.begin() as db:
        row, history, original = load(db, s, key)
        if row.status != "draft" or row.version != body.expected_version:
            raise HTTPException(409, "Review changed or finalized")
        content = Content.model_validate(history[0].content)
        if body.action == "edited":
            ids = body.positions or []
            if (
                not ids
                or len(set(ids)) != len(ids)
                or min(ids) < 0
                or max(ids) >= len(original.lines)
            ):
                raise HTTPException(422, "Select valid source lines")
            content = compose([original.lines[i] for i in ids], row.kind)
            if set(original.conflicts) - set(content.conflicts):
                raise HTTPException(422, "Keep conflicting evidence together")
        elif body.action == "rejected" and not (body.reason or "").strip():
            raise HTTPException(422, "Rejection reason required")
        version(
            db,
            s.t,
            row.patient_id,
            s.actor,
            key,
            row.version + 1,
            content,
            body.action,
            body.reason,
        )
        s.q(
            db,
            "UPDATE summaries SET version=version+1,status=:status WHERE tenant_id=:t AND id=:id",
            id=key,
            status="draft" if body.action == "edited" else body.action,
        )
        s.log(db, "Summary " + body.action, row.patient_id)
        return {"id": key}
