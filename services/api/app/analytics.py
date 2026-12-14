import json
import time
from collections import Counter
from datetime import date
from statistics import mean
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import engine
from app.evaluate import suite
from app.models import Config
from app.routes import S

router = APIRouter()


def admin(s):
    if s.role != "admin":
        raise HTTPException(403, "Administrator required")


class Experiment(BaseModel):
    dataset: Literal["offline", "challenge", "all"] = "all"
    k: int = Field(6, ge=1, le=8)
    method: Literal["fixture", "vector", "keyword", "hybrid"] = "fixture"
    provider: Literal["offline"] = "offline"


@router.post("/evaluations/run")
def execute(body: Experiment, s: S):
    admin(s)
    start = time.perf_counter()
    with engine.begin() as db:
        if not s.item(
            db, "SELECT pg_try_advisory_xact_lock(hashtext(CAST(:t AS text))) ok"
        ).ok:
            raise HTTPException(409, "An evaluation is already running")
        result = suite(body.dataset, body.k, Config(), body.method)
        duration = round((time.perf_counter() - start) * 1000, 2)
        row = s.item(
            db,
            """INSERT INTO evaluation_runs(tenant_id,actor_id,dataset,config,results,duration_ms)
        VALUES(:t,:actor,:dataset,CAST(:config AS jsonb),CAST(:results AS jsonb),:duration) RETURNING id""",
            actor=s.actor,
            dataset=body.dataset,
            config=body.model_dump_json(),
            results=json.dumps(result),
            duration=duration,
        )
        return {"id": row.id}


@router.get("/evaluations")
def evaluations(s: S):
    admin(s)
    with engine.connect() as db:
        return [
            dict(r)
            for r in s.q(
                db,
                """SELECT id,dataset,config,created_at,duration_ms,results-'details' metrics FROM evaluation_runs
        WHERE tenant_id=:t ORDER BY created_at DESC LIMIT 50""",
            )
        ]


@router.get("/evaluations/{key}")
def report(key: UUID, s: S):
    admin(s)
    with engine.connect() as db:
        return dict(
            s.item(
                db,
                "SELECT id,dataset,config,created_at,duration_ms,results FROM evaluation_runs WHERE tenant_id=:t AND id=:key",
                key=key,
            )
        )


@router.get("/metrics/ai")
def metrics(
    s: S,
    start: date | None = None,
    end: date | None = None,
    provider: str = "",
    model: str = "",
    status: str = "",
    operation: str = "",
):
    admin(s)
    if start and end and start > end:
        raise HTTPException(422, "Invalid date range")
    with engine.connect() as db:
        rows = s.q(
            db,
            """WITH events AS (
        SELECT id,created_at,'assistant' AS operation,metadata-'chunks' AS m,jsonb_array_length(metadata->'chunks') AS chunks
        FROM ai_turns WHERE tenant_id=:t
        UNION ALL
        SELECT id,created_at,'summary',jsonb_build_object('mode',provider,'model',model,'status','generated','duration_ms',latency_ms),NULL
        FROM summaries WHERE tenant_id=:t)
        SELECT * FROM events WHERE (CAST(:start AS date) IS NULL OR (created_at AT TIME ZONE 'UTC')::date>=:start)
        AND (CAST(:end AS date) IS NULL OR (created_at AT TIME ZONE 'UTC')::date<=:end)
        AND (:provider='' OR m->>'mode'=:provider) AND (:model='' OR m->>'model'=:model)
        AND (:status='' OR m->>'status'=:status) AND (:operation='' OR operation=:operation)
        ORDER BY created_at DESC""",
            start=start,
            end=end,
            provider=provider,
            model=model,
            status=status,
            operation=operation,
        ).all()
        indexes = s.q(
            db,
            "SELECT status,count(*) n,sum(greatest(attempts-1,0)) retries FROM evidence_indexes WHERE tenant_id=:t GROUP BY status",
        ).all()

        def distribution(key):
            return Counter(r.m[key] for r in rows if r.m.get(key))

        def average(key):
            values = [r.m[key] for r in rows if r.m.get(key) is not None]
            return round(mean(values), 2) if values else None

        def measured(values):
            known = [v for v in values if v is not None]
            return sum(known) if known else None

        return {
            "total": len(rows),
            "statuses": distribution("status"),
            "providers": distribution("mode"),
            "models": distribution("model"),
            "failures": distribution("error"),
            "latency": {
                k: average(k) for k in ["duration_ms", "retrieval_ms", "generation_ms"]
            },
            "chunks": measured(r.chunks for r in rows),
            "citations": measured(r.m.get("citations") for r in rows),
            "cost": measured(r.m.get("estimated_usd") for r in rows),
            "tokens": {
                k: measured(r.m.get("usage", {}).get(k) for r in rows)
                for k in ["input_tokens", "output_tokens", "embedding_tokens"]
            },
            "indexes": [dict(r) for r in indexes],
            "recent": [dict(r) for r in rows[:50]],
        }
