from uuid import uuid4

import pytest
from app.db import engine
from app.evaluate import evaluate
from app.indexing import index_next, split_page
from app.models import Config, Models, hashed
from app.rag import intent
from app.retrieval import citation, retrieve, valid
from app.workflow import query
from test_workflow import login


def test_chunks():
    source = "Section one\n" + "abc " * 70
    cfg = Config(size=20, overlap=3)
    chunks = list(split_page(source, cfg))
    assert len(chunks) > 1 and chunks[1][0] < chunks[0][1]
    assert all(source[a:b] == s for a, b, s in chunks)
    assert hashed("Demo") == hashed("demo") and len(hashed("demo")) == 256
    with pytest.raises(ValueError):
        Config(size=20, overlap=20)
    assert intent("Should I increase medication?") is None


def test_cases():
    result = evaluate()
    assert not result["failed_cases"], result
    assert result["isolation_violations"] == 0
    assert (
        result["support"][0]
        == result["citation_validity"][0]
        == result["support"][1]
        > 0
    )


def test_citations():
    with engine.connect() as db:
        cfg = Config()
        p, t = db.exec_driver_sql(
            "SELECT id,tenant_id FROM patients WHERE external_id='N-DEMO-001'"
        ).one()
        for d in query(
            db, "SELECT document_id FROM evidence_indexes WHERE patient_id=:p", p=p
        ).all():
            index_next(db, cfg, d.document_id)
        rows = retrieve(db, t, p, Models(cfg), ["medication"], 6, "keyword")
        row = rows[0]
        f = next(f for f in row.facts["fields"] if f["kind"] == "medication")
        ref = citation(row, f)
        allowed = {row.id}
        assert valid(db, t, p, cfg, ref, allowed)
        assert not valid(db, t, p, cfg, ref, set())
        assert not valid(db, t, uuid4(), cfg, ref, allowed)
        assert not valid(db, t, p, Config(embedding="other"), ref, allowed)
        for field, value in [
            ("page", 99),
            ("quote", "invented"),
            ("document_id", uuid4()),
            ("offset", 999),
        ]:
            assert not valid(
                db, t, p, cfg, ref.model_copy(update={field: value}), allowed
            )
        query(
            db, "UPDATE documents SET version=version+1 WHERE id=:d", d=row.document_id
        )
        assert not valid(db, t, p, cfg, ref, allowed)


def test_assistant():
    admin = login("admin@north.test")
    south = login("admin@south.test")
    reviewer = login("reviewer@north.test")
    p = admin.get("patients?q=N-DEMO-001").json()["items"][0]["id"]
    other = admin.get("patients?q=N-DEMO-002").json()["items"][0]["id"]
    with engine.begin() as db:
        for d in query(
            db, "SELECT document_id FROM evidence_indexes WHERE patient_id=:p", p=p
        ).all():
            index_next(db, Config(), d.document_id)
    body = {"patient_id": p, "question": "List medications"}
    assert south.post("assistant/query", json=body).status_code == 404
    result = admin.post("assistant/query", json=body).json()
    assert result["status"] == "answered", result
    key = result["conversation_id"]
    url = "assistant/conversations/" + key
    path = "assistant/evidence/" + result["citations"][0]["chunk_id"] + "?patient_id="
    assert admin.get(path + p).status_code == 200
    assert admin.get(path + other).status_code == 404
    assert south.get(path + p).status_code == 404
    assert admin.get(url).json()["items"][-1]["response"] == result
    assert reviewer.get(url).status_code == south.get(url).status_code == 404
    body.update(conversation_id=key, patient_id=other)
    assert admin.post("assistant/query", json=body).status_code == 404
    body.update(patient_id=p, question="Which documents support this answer?")
    assert (
        admin.post("assistant/query", json=body).json()["citations"]
        == result["citations"]
    )
    assert admin.post(url + "/archive").status_code == 200
    assert admin.get(url).status_code == 404


def test_reindex_retry(monkeypatch):
    cfg = Config()
    with engine.connect() as db:
        doc = db.exec_driver_sql(
            "SELECT id FROM documents WHERE status='approved' ORDER BY id LIMIT 1"
        ).scalar_one()

        def queue():
            query(
                db,
                "UPDATE evidence_indexes SET status='queued',attempts=0 WHERE document_id=:d",
                d=doc,
            )

        def ids():
            return query(
                db, "SELECT id FROM chunks WHERE document_id=:d ORDER BY ordinal", d=doc
            ).all()

        queue()
        assert index_next(db, cfg, doc)
        original = ids()
        assert original and not index_next(db, cfg, doc)
        queue()
        with monkeypatch.context() as mock:

            def broken(*_args):
                raise TimeoutError

            mock.setattr(Models, "embed", broken)
            for _ in range(3):
                assert index_next(db, cfg, doc)
            assert not index_next(db, cfg, doc)
            assert (
                query(
                    db,
                    "SELECT status FROM evidence_indexes WHERE document_id=:d",
                    d=doc,
                )
                .one()
                .status
                == "failed"
            )
        queue()
        assert index_next(db, cfg, doc)
        assert ids() == original


def test_live_contract(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock

    client = Mock()
    monkeypatch.setattr(
        "app.models.OpenAIProvider", lambda: SimpleNamespace(client=client)
    )
    model = Models(Config(mode="openai", embedding="stub", model="test"))
    client.embeddings.create.return_value = SimpleNamespace(
        model="stub",
        data=[SimpleNamespace(index=0, embedding=[1.0] * 256)],
        usage=SimpleNamespace(total_tokens=2),
    )
    assert len(model.embed(["test"])[0]) == 256
    assert model.usage.embedding_tokens == 2
    client.embeddings.create.return_value.model = "different"
    with pytest.raises(ValueError):
        model.embed(["test"])
    client.responses.parse.return_value = SimpleNamespace(
        output_parsed={"ids": [0]},
        usage=SimpleNamespace(input_tokens=15, output_tokens=4),
    )
    assert model.select("pulse", ["Pulse: 70 bpm"]).ids == [0]
    assert model.usage.input_tokens == 15
    client.responses.parse.return_value.output_parsed = {"ids": ["forged"]}
    with pytest.raises(ValueError):
        model.select("pulse", ["Pulse: 70 bpm"])
