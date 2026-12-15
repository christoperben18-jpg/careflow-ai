import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import text

from app.db import ROOT, engine
from app.extract import extract
from app.provider import MockProvider, provider
from app.storage import LocalStorage

GOLDEN = (ROOT / "fixtures/synthetic/golden.txt").read_bytes().decode()
store = LocalStorage(
    Path(os.environ["CAREFLOW_BLOB_ROOT"])
    if os.getenv("CAREFLOW_BLOB_ROOT")
    else ROOT / ".local" / "blobs"
)


def query(db, sql, **params):
    return db.execute(text(sql), params).mappings()


def audit(db, t, action, p, d=None, actor=None, request=None):
    query(
        db,
        """INSERT INTO audit_events(tenant_id,actor_id,action,target_type,target_id,patient_id,request_id)
    VALUES(:t,:actor,:action,:kind,:target,:p,:request)""",
        t=t,
        actor=actor,
        action=action,
        kind="document" if d else "patient",
        target=d or p,
        p=p,
        request=request or uuid4(),
    )


def enqueue(db, t, p, name, media, data, actor=None, request=None):
    sha = hashlib.sha256(data).hexdigest()
    row = query(
        db,
        """INSERT INTO documents(tenant_id,patient_id,filename,media_type,object_key,sha256,bytes)
    VALUES(:t,:p,:name,:media,gen_random_uuid(),:sha,:size) ON CONFLICT DO NOTHING RETURNING id""",
        t=t,
        p=p,
        name=name,
        media=media,
        sha=sha,
        size=len(data),
    ).first()
    if not row:
        return None
    key = store.put(t, data, media)
    query(
        db,
        "UPDATE documents SET object_key=:key WHERE tenant_id=:t AND id=:d",
        key=key,
        t=t,
        d=row.id,
    )
    query(
        db,
        "INSERT INTO jobs(tenant_id,document_id,attempt) VALUES(:t,:d,1)",
        t=t,
        d=row.id,
    )
    audit(db, t, "Uploaded", p, row.id, actor, request)
    return row.id


def process(seed=None):
    with engine.begin() as db:
        clause = " AND j.tenant_id=:t AND j.document_id=:d" if seed else ""
        job = query(
            db,
            """SELECT j.id,j.tenant_id,j.document_id,d.patient_id,d.object_key,d.media_type,d.sha256,j.started_at,p.external_id
        FROM jobs j JOIN documents d ON (j.tenant_id,j.document_id)=(d.tenant_id,d.id)
        JOIN patients p ON (p.tenant_id,p.id)=(d.tenant_id,d.patient_id) WHERE (j.status='queued' OR (j.status='processing' AND j.started_at<now()-interval '2 minutes'))
        AND d.status IN ('queued','processing')"""
            + clause
            + " ORDER BY j.created_at LIMIT 1 FOR UPDATE OF j,d SKIP LOCKED",
            **({"t": seed[0], "d": seed[1]} if seed else {}),
        ).first()
        if not job:
            return False
        t, d = job.tenant_id, job.document_id
        args = {"t": t, "d": d, "job": job.id}
        query(
            db,
            "UPDATE jobs SET status='processing',started_at=now() WHERE tenant_id=:t AND id=:job",
            **args,
        )
        query(
            db,
            "UPDATE documents SET status='processing' WHERE tenant_id=:t AND id=:d",
            **args,
        )
    start = time.monotonic()
    error = None
    try:
        if job.started_at:
            raise TimeoutError()
        data = store.read(t, job.object_key)
        if hashlib.sha256(data).hexdigest() != job.sha256:
            raise ValueError()
        if seed:
            pages = [data.decode()]
        else:
            result = subprocess.run(
                [sys.executable, "-m", "app.parser", job.media_type],
                input=data,
                capture_output=True,
                timeout=15,
                check=False,
            )
            if result.returncode:
                raise ValueError()
            pages = json.loads(result.stdout)
            if isinstance(pages, str):
                error = pages
                raise ValueError()
        model = provider()
        if not isinstance(model, MockProvider):
            error = "Live document processing disabled in M1"
            raise TypeError()
        draft = model.extract(
            pages,
            bool(seed and seed[2])
            or len(pages) == 1
            and pages[0].strip().replace("\r", "")
            == GOLDEN.replace("N-DEMO-001", job.external_id).strip().replace("\r", ""),
        )
    except Exception:  # noqa: BLE001
        error = (
            error
            or "Processing failed. Check file integrity, field formats or worker timeout."
        )
    with engine.begin() as db:
        if not query(
            db,
            "SELECT id FROM jobs WHERE tenant_id=:t AND id=:job AND status='processing' FOR UPDATE",
            **args,
        ).first():
            return True
        if not error:
            for i, page in enumerate(pages, 1):
                query(
                    db,
                    "INSERT INTO document_pages(tenant_id,document_id,page_number,content) VALUES(:t,:d,:i,:content)",
                    **args,
                    i=i,
                    content=page,
                )
            query(
                db,
                """INSERT INTO extraction_runs(tenant_id,document_id,provider,model,schema_version,prompt_version,latency_ms,output_json)
            VALUES(:t,:d,'mock','label-parser-v1',1,'offline-v1',:ms,CAST(:output AS jsonb))""",
                **args,
                ms=int((time.monotonic() - start) * 1000),
                output=draft.model_dump_json(),
            )
        query(
            db,
            "UPDATE jobs SET status=:state,error=:error,finished_at=now() WHERE tenant_id=:t AND id=:job",
            **args,
            state="failed" if error else "completed",
            error=error,
        )
        query(
            db,
            "UPDATE documents SET status=:state WHERE tenant_id=:t AND id=:d",
            **args,
            state="failed" if error else "needs_review",
        )
        audit(db, t, "Processing failed" if error else "Draft ready", job.patient_id, d)
    return True


def decide(db, t, d, actor, decision, version, changes, reason, request=None):
    row = query(
        db,
        """SELECT p.external_id,d.patient_id,d.status,d.version,x.output_json,x.id FROM documents d JOIN patients p ON (p.tenant_id,p.id)=(d.tenant_id,d.patient_id)
    JOIN extraction_runs x ON (x.tenant_id,x.document_id)=(d.tenant_id,d.id)
    WHERE d.tenant_id=:t AND d.id=:d FOR UPDATE OF d""",
        t=t,
        d=d,
    ).first()
    if not row:
        raise HTTPException(404, "Review not found")
    if row.status != "needs_review" or version != row.version:
        raise HTTPException(409, "Review already changed")
    pages = query(
        db,
        "SELECT content FROM document_pages WHERE tenant_id=:t AND document_id=:d ORDER BY page_number",
        t=t,
        d=d,
    ).all()
    canonical = extract([p.content for p in pages]).model_dump(mode="json")
    output = row.output_json
    if decision == "approved":
        if any(
            f["kind"] == "patient" and f["value"] != row.external_id
            for f in canonical["fields"]
        ):
            raise HTTPException(
                422,
                "Source patient identifier differs from this record. Reject and check the patient.",
            )
        for index, value in changes.items():
            if not 0 <= index < len(output["fields"]):
                raise HTTPException(422, "Invalid field")
            output["fields"][index]["value"] = value.strip()
        if not canonical["fields"] or output["fields"] != canonical["fields"]:
            raise HTTPException(
                422, "Correct each value to match its cited source or reject the draft"
            )
        output = canonical
    elif not reason or not reason.strip():
        raise HTTPException(422, "Give a rejection reason")
    query(
        db,
        """INSERT INTO reviews(tenant_id,extraction_id,reviewer_id,decision,corrected_json,reason)
    VALUES(:t,:x,:actor,:decision,CAST(:output AS jsonb),:reason)""",
        t=t,
        x=row.id,
        actor=actor,
        decision=decision,
        output=json.dumps(output),
        reason=reason,
    )
    query(
        db,
        "UPDATE documents SET status=:decision,version=version+1 WHERE tenant_id=:t AND id=:d",
        decision=decision,
        t=t,
        d=d,
    )
    audit(db, t, decision.title(), row.patient_id, d, actor, request)
