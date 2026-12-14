"""Rollback-only synthetic evaluation against native PostgreSQL."""

import json
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
from math import ceil
from statistics import mean, median
from unittest.mock import patch
from uuid import uuid4, uuid5

from app.db import ROOT, engine
from app.extract import extract
from app.indexing import index_next
from app.models import Config, Models
from app.rag import Question, run
from app.retrieval import valid
from app.workflow import query


def evaluate(dataset="offline", k=6, cfg=None, method="fixture"):
    if dataset not in ("offline", "challenge") or not 1 <= k <= 8:
        raise ValueError("Invalid dataset or k")
    raw = (ROOT / "evals" / (dataset + ".json")).read_bytes()
    fixture = json.loads(raw)
    cfg = cfg or Config()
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
            if not index_next(db, cfg, d):
                raise RuntimeError("Evaluation index unavailable")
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
                if mode == "malformed":
                    scope.enter_context(
                        patch.object(Models, "select", return_value={"ids": "invalid"})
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
                    top_k=k,
                    method=method
                    if method != "fixture"
                    else (mode if mode in ("keyword", "vector") else "hybrid"),
                )
                result, meta = run(db, t, body, cfg, uuid4())
                ordered = [keys[key] for key in meta["chunks"]]
                got = set(ordered)
                before_valid, before_support = verified, supported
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
                facts = truth if isinstance(truth, list) else []
                quotes = [c.quote for c in result.citations]
                case_supported = supported - before_support
                case_valid = verified - before_valid
                ok = (
                    ok
                    and not got.intersection({"foreign", "other"})
                    and case_valid == case_supported == len(quotes)
                )
                cases.append(
                    {
                        "id": i,
                        "question": question,
                        "expected": truth,
                        "status": result.status,
                        "actual": result.answer,
                        "passed": ok,
                        "failure": None
                        if ok
                        else "Expected evidence, scope or response mismatch",
                        "required": len(facts),
                        "covered": sum(f in quotes for f in facts),
                        "expected_sources": expected,
                        "retrieved": ordered,
                        "evidence": [
                            {
                                "source": keys[str(c.chunk_id)],
                                "quote": c.quote,
                                "date": c.date,
                            }
                            for c in result.citations
                        ],
                        "valid": case_valid,
                        "supported": case_supported,
                        "excerpt_matches": sum(
                            c.quote in fixture["sources"][keys[str(c.chunk_id)]]
                            for c in result.citations
                        ),
                        "claims": len(result.answer.splitlines())
                        if result.status == "answered"
                        else 0,
                        "conflict_expected": "conflict" in expected,
                        "conflict_flagged": any(
                            w.startswith("Sources differ") for w in result.warnings
                        ),
                        "reciprocal_rank": next(
                            (
                                1 / n
                                for n, key in enumerate(ordered, 1)
                                if key in expected
                            ),
                            0,
                        ),
                        "abstention": result.abstained == isinstance(truth, str),
                        "ms": result.duration_ms,
                        "retrieval_ms": meta["retrieval_ms"],
                        "generation_ms": meta["generation_ms"],
                        "usage": meta["usage"],
                        "estimated_usd": meta.get("estimated_usd"),
                        "method": body.method,
                        "error": meta.get("error"),
                        "fault": mode
                        if mode not in ("hybrid", "keyword", "vector")
                        else None,
                    }
                )
                savepoint.rollback()
        db.rollback()
    return aggregate(
        cases,
        {
            "mode": cfg.mode,
            "dataset": dataset,
            "version": sha256(raw).hexdigest(),
            "k": k,
            "method": method,
            "prompt": "select-v1",
            "model": cfg.model,
            "embedding": cfg.profile,
        },
    )


def aggregate(cases, config):
    hits = sum(len(set(c["expected_sources"]) & set(c["retrieved"])) for c in cases)
    relevant = sum(len(c["expected_sources"]) for c in cases)
    returned = sum(len(c["retrieved"]) for c in cases if c["expected_sources"])

    def total(name):
        return sum(c[name] for c in cases)

    def check(subset):
        return [sum(c["passed"] for c in subset), len(subset)]

    times = sorted(c["ms"] for c in cases)
    citations = sum(len(c["evidence"]) for c in cases)
    supported, verified = total("supported"), total("valid")
    patient = sum("other" in c["retrieved"] for c in cases)
    tenant = sum("foreign" in c["retrieved"] for c in cases)
    conflicts = [c for c in cases if c["conflict_expected"]]
    positive = [c for c in cases if c["expected_sources"]]
    usage = Counter()
    costs = []
    for case in cases:
        usage.update({k: v for k, v in case["usage"].items() if v is not None})
        if case["estimated_usd"] is not None:
            costs.append(case["estimated_usd"])
    return {
        **config,
        "details": cases,
        "usage": dict(usage) or None,
        "estimated_usd": sum(costs) if costs else None,
        "required_facts": [total("covered"), total("required")],
        "unsupported_claims": [total("claims") - supported, total("claims")],
        "citation_completeness": [citations, total("claims")],
        "source_matches": [total("excerpt_matches"), citations],
        "contradictions": [
            sum(c["conflict_flagged"] for c in conflicts),
            len(conflicts),
        ],
        "mrr": round(mean(c["reciprocal_rank"] for c in positive), 4),
        "median_ms": median(times),
        "p95_ms": times[ceil(len(times) * 0.95) - 1],
        "retrieval_ms": round(mean(c["retrieval_ms"] for c in cases), 2),
        "generation_ms": round(mean(c["generation_ms"] for c in cases), 2),
        "failure_rate": [
            sum(c["status"] == "processing_failure" for c in cases),
            len(cases),
        ],
        "unexpected_failures": [
            sum(
                c["status"] == "processing_failure"
                and c["expected"] != "processing_failure"
                for c in cases
            ),
            len(cases),
        ],
        "unsupported_requests": check(
            [c for c in cases if c["expected"] == "unsupported_request"]
        ),
        "missing_evidence": check(
            [c for c in cases if c["expected"] == "insufficient_evidence"]
        ),
        "cross_patient": patient,
        "cross_tenant": tenant,
        "retry_rate": None,
        "cases": len(cases),
        "correct": sum(c["passed"] for c in cases),
        "abstention_agreement": sum(c["abstention"] for c in cases),
        "recall": [hits, relevant],
        "precision": [hits, returned],
        "citation_validity": [verified, citations],
        "support": [supported, citations],
        "isolation_violations": tenant + patient,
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


def suite(dataset="all", k=6, cfg=None, method="fixture"):
    if dataset != "all":
        return evaluate(dataset, k, cfg, method)
    a, b = (evaluate(name, k, cfg, method) for name in ("offline", "challenge"))
    rows = a["details"] + b["details"]
    for i, row in enumerate(rows, 1):
        row["id"] = i
    return aggregate(
        rows,
        {
            "dataset": "all",
            "version": sha256((a["version"] + b["version"]).encode()).hexdigest(),
            **{
                key: a[key]
                for key in ("method", "mode", "prompt", "model", "embedding", "k")
            },
        },
    )


if __name__ == "__main__":
    import argparse

    from app.models import settings

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dataset", choices=["offline", "challenge", "all"], default="all"
    )
    parser.add_argument("--k", type=int, default=6)
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--method",
        choices=["fixture", "vector", "keyword", "hybrid"],
        default="fixture",
    )
    args = parser.parse_args()
    cfg = settings() if args.live else Config()
    if args.live and cfg.mode != "openai":
        parser.error("Live mode requires RAG_PROVIDER=openai")
    report = suite(args.dataset, args.k, cfg, args.method)
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, indent=2))
