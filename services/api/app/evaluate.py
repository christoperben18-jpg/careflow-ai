"""Rollback-only synthetic evaluation against native PostgreSQL."""

import json
from contextlib import ExitStack
from statistics import mean
from unittest.mock import patch
from uuid import uuid4, uuid5

from app.db import ROOT, engine
from app.extract import extract
from app.indexing import index_next
from app.models import Config, Models
from app.rag import Question, run
from app.retrieval import valid
from app.workflow import query


def evaluate():
    fixture = json.loads((ROOT / "evals/offline.json").read_text())
    cfg = Config()
    t, p, other = uuid4(), uuid4(), uuid4()
    foreign = uuid4()
    keys = {}
    cases = []
    hits = returned = relevant = supported = verified = citations = violations = 0
    with engine.connect() as db:
        for org in [t, foreign]:
            query(
                db,
                "INSERT INTO organizations(id,name) VALUES(:id,:name)",
                id=org,
                name=str(org),
            )
            query(
                db,
                "INSERT INTO memberships(id,tenant_id,user_id,role) VALUES(:id,:t,:user,'admin')",
                id=org,
                t=org,
                user=add_user(db, org),
            )
        for org, person in [(t, p), (t, other), (foreign, foreign)]:
            query(
                db,
                """INSERT INTO patients(id,tenant_id,external_id,first_name,last_name,birth_date)
            VALUES(:id,:t,:mrn,'Evaluation','Fixture','1990-01-01')""",
                id=person,
                t=org,
                mrn=str(person),
            )
        for name, source in fixture["sources"].items():
            org = foreign if name == "foreign" else t
            person = {"foreign": foreign, "other": other}.get(name, p)
            d = uuid5(person, name)
            args = {
                "d": d,
                "t": org,
                "p": person,
                "name": name,
                "src": source,
                "output": extract([source]).model_dump_json(),
            }
            query(
                db,
                """INSERT INTO documents(id,tenant_id,patient_id,filename,media_type,object_key,sha256,bytes,status)
            VALUES(:d,:t,:p,:name,'text/plain',:d,:name,100,'approved')""",
                **args,
            )
            query(
                db,
                "INSERT INTO document_pages(tenant_id,document_id,page_number,content) VALUES(:t,:d,1,:src)",
                **args,
            )
            query(
                db,
                """INSERT INTO extraction_runs(id,tenant_id,document_id,provider,model,schema_version,prompt_version,latency_ms,output_json)
            VALUES(:d,:t,:d,'mock','fixture',1,'fixture',0,CAST(:output AS jsonb))""",
                **args,
            )
            query(
                db,
                """INSERT INTO reviews(tenant_id,extraction_id,reviewer_id,decision,corrected_json)
            VALUES(:t,:d,:t,'approved',CAST(:output AS jsonb))""",
                **args,
            )
            assert index_next(db, cfg, d)
            chunk = query(db, "SELECT id FROM chunks WHERE document_id=:d", d=d).one()
            keys[str(chunk.id)] = name
        for i, case in enumerate(fixture["cases"], 1):
            question, expected, truth, *options = case
            mode = options[0] if options else "hybrid"
            with ExitStack() as scope:
                savepoint = db.begin_nested()
                if mode == "provider_failure":
                    scope.enter_context(
                        patch.object(Models, "embed", side_effect=TimeoutError)
                    )
                if mode == "invalid_citation":
                    scope.enter_context(
                        patch.object(Models, "select", return_value={"ids": [99]})
                    )
                if mode == "superseded":
                    query(
                        db,
                        "UPDATE documents SET version=version+1 WHERE id=:id",
                        id=uuid5(p, "visit"),
                    )
                if mode == "deleted":
                    query(
                        db,
                        "DELETE FROM document_pages WHERE document_id=:id",
                        id=uuid5(p, "visit"),
                    )
                body = Question(
                    patient_id=p,
                    question=question,
                    conversation_id=uuid4(),
                    method=mode if mode in ("keyword", "vector") else "hybrid",
                )
                result, meta = run(db, t, body, cfg, uuid4())
                got = {keys[key] for key in meta["chunks"]}
                violations += len(got.intersection({"foreign", "other"}))
                if expected:
                    hits += len(got.intersection(expected))
                    returned += len(got)
                    relevant += len(expected)
                for c in result.citations:
                    citations += 1
                    verified += int(
                        valid(
                            db,
                            t,
                            p,
                            cfg,
                            c,
                            {c.chunk_id}
                            if str(c.chunk_id) in meta["chunks"]
                            else set(),
                        )
                    )
                    name = keys[str(c.chunk_id)]
                    supported += int(
                        name in expected
                        and c.quote in truth
                        and c.quote in fixture["sources"][name]
                        and (not c.date or c.date in fixture["sources"][name])
                    )
                if isinstance(truth, list):
                    ok = result.status == "answered" and sorted(
                        c.quote for c in result.citations
                    ) == sorted(truth)
                    if "conflict" in expected:
                        ok = ok and bool(result.warnings)
                else:
                    ok = result.status == truth and not result.citations
                cases.append(
                    {
                        "id": i,
                        "passed": ok,
                        "abstention": result.abstained == isinstance(truth, str),
                        "ms": result.duration_ms,
                        "status": result.status,
                    }
                )
                savepoint.rollback()
        db.rollback()
    return {
        "mode": "offline",
        "k": 6,
        "cases": len(cases),
        "correct": sum(c["passed"] for c in cases),
        "abstention_agreement": sum(c["abstention"] for c in cases),
        "recall": [hits, relevant],
        "precision": [hits, returned],
        "citation_validity": [verified, citations],
        "support": [supported, citations],
        "isolation_violations": violations,
        "mean_ms": round(mean(c["ms"] for c in cases), 2),
        "failed_cases": [c["id"] for c in cases if not c["passed"]],
    }


def add_user(db, key):
    query(
        db,
        "INSERT INTO users(id,email,password_hash) VALUES(:id,:email,'disabled')",
        id=key,
        email=f"{key}@example.test",
    )
    return key


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
