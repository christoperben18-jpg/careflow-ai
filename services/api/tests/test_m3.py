import json
from copy import deepcopy
from uuid import uuid4

import pytest
from app.db import ROOT
from app.fhir import validate
from app.rag import intent
from test_workflow import login


@pytest.fixture
def session():
    a = login("admin@north.test")
    p = a.get("patients?q=N-DEMO-001").json()["items"][0]["id"]
    return a, p


def test_mapping(session):
    c, p = session
    url = f"patients/{p}/fhir"
    res = c.get(url + "?download=true")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"] == "application/fhir+json"
    items = [e["resource"] for e in validate(res.json())["entry"]]
    assert {r["resourceType"] for r in items} == {
        "Patient",
        "Encounter",
        "Observation",
        "DocumentReference",
        "Condition",
        "AllergyIntolerance",
        "MedicationStatement",
    }
    for r in items:
        if r["resourceType"] == "Observation":
            assert r["valueQuantity"]["unit"] and "coding" not in r["code"]
            assert r["effectiveDateTime"]
            assert c.get(url + "?resource=Observation/" + r["id"]).json() == r
    assert c.get(url + "?resource=Patient/invalid").status_code == 404
    assert login("admin@south.test").get(url).status_code == 404


def test_import(session):
    c, _ = session
    bundle = json.loads((ROOT / "fixtures/synthetic/import.json").read_text())
    person = bundle["entry"][0]["resource"]
    person["identifier"][0]["value"] = uuid4().hex.upper()
    person["id"] = uuid4().hex
    for item in bundle["entry"][1:]:
        item["resource"]["subject"]["reference"] = "Patient/" + person["id"]
    url = "fhir/import"
    body = {"resource": bundle, "synthetic": True}
    assert c.post(url, json={**body, "confirm": "true"}).status_code == 422
    assert (
        c.post(
            url,
            content='{"resource":{"number":1e999},"synthetic":true}',
            headers={"content-type": "application/json"},
        ).status_code
        == 422
    )
    for field, value in [
        ("subject", {"reference": "Patient/wrong"}),
        ("encounter", {"reference": "Encounter/missing"}),
        ("resourceType", "Device"),
        ("valueQuantity", {"value": "bad", "unit": "kg"}),
        ("modifierExtension", []),
    ]:
        bad = deepcopy(body)
        bad["resource"]["entry"][-1]["resource"][field] = value
        assert c.post(url, json=bad).status_code == 422
    assert c.post(url, json={**body, "synthetic": False}).status_code == 422
    assert login("viewer@south.test").post(url, json=body).status_code == 403
    preview = c.post(url, json=body).json()
    assert preview["total"] == 3
    body.update(confirm=True, digest=preview["digest"])
    bad = deepcopy(body)
    bad["resource"]["entry"][0]["resource"]["birthDate"] = "1990-01-01"
    assert c.post(url, json=bad).status_code == 409
    assert login("admin@south.test").post(url, json=body).status_code == 409
    res = c.post(url, json=body)
    assert res.status_code == 200, res.text
    p = res.json()["patient_id"]
    assert c.get(f"patients/{p}/fhir").json() == preview["bundle"]
    assert c.post(url, json=body).status_code == 409
    assert "Imported FHIR" in c.get(f"patients/{p}/timeline").text


def test_summary(session):
    c, p = session
    south = login("admin@south.test")
    url = f"patients/{p}/summary"
    assert south.post(url, json={"kind": "record"}).status_code == 404
    assert (
        c.post(url, json={"kind": "document", "document_id": str(uuid4())}).status_code
        == 404
    )
    for kind in [
        "medication",
        "encounter",
        "laboratory",
        "follow-up",
        "SOAP",
        "record",
    ]:
        key = c.post(url, json={"kind": kind}).json()["id"]
        path = "summaries/" + key
        content = c.get(path).json()["versions"][0]["content"]
        for f in content["lines"]:
            pages = c.get("documents/" + f["document_id"] + "/pages").json()
            assert f["quote"] in pages[f["page"] - 1]["content"]
        if kind == "SOAP":
            assert {"Assessment", "Plan"} <= set(content["missing"])
            assert (
                c.post(
                    path + "/review", json={"expected_version": 1, "action": "rejected"}
                ).status_code
                == 422
            )
            assert (
                c.post(
                    path + "/review",
                    json={
                        "expected_version": 1,
                        "action": "rejected",
                        "reason": "Missing evidence",
                    },
                ).status_code
                == 200
            )
    assert content["conflicts"]
    assert south.get(path).status_code == 404
    assert (
        c.post(
            path + "/review",
            json={"expected_version": 1, "action": "edited", "positions": [9999]},
        ).status_code
        == 422
    )
    positions = [
        f["position"] for f in content["lines"] if f["section"] != "Medications"
    ]
    assert (
        c.post(
            path + "/review",
            json={"expected_version": 1, "action": "edited", "positions": positions},
        ).status_code
        == 200
    )
    approval = {"expected_version": 2, "action": "approved"}
    assert south.post(path + "/review", json=approval).status_code == 404
    assert c.post(path + "/review", json=approval).status_code == 200
    assert c.post(path + "/review", json=approval).status_code == 409
    versions = c.get(path).json()["versions"]
    assert (
        len(versions) == 3
        and versions[-1]["content"] == content
        and versions[0]["actor"] == "admin@north.test"
    )


def test_ops(session):
    c, p = session
    reviewer = login("reviewer@north.test")
    for url in ["metrics/ai", "evaluations"]:
        assert reviewer.get(url).status_code == 403
    assert reviewer.post("evaluations/run", json={}).status_code == 403
    res = c.post("evaluations/run", json={"dataset": "all"})
    assert res.status_code == 200, res.text
    key = res.json()["id"]
    report = c.get("evaluations/" + key).json()["results"]
    assert report["cases"] == len(report["details"]) == 50
    assert report["correct"] == sum(case["passed"] for case in report["details"])
    assert report["p95_ms"] >= report["median_ms"]
    assert 0 < report["mrr"] <= 1 and not report["isolation_violations"]
    assert login("admin@south.test").get("evaluations/" + key).status_code == 404
    assert c.get("metrics/ai?start=2026-01-01&end=2025-01-01").status_code == 422
    before = c.get("metrics/ai?operation=assistant").json()["total"]
    assert (
        c.post(
            "assistant/query", json={"patient_id": p, "question": "What blood type?"}
        ).status_code
        == 200
    )
    m = c.get("metrics/ai?operation=assistant").json()
    assert m["total"] == before + 1 and "question" not in str(m["recent"])
    assert c.get("metrics/ai?model=none").json()["total"] == 0


def test_guards(session):
    c, _ = session
    assert (
        intent("What is the documented medication dosage and frequency?")
        == "medication"
    )
    assert intent("Should I change the documented medication dosage?") is None
    assert c.get("me", headers={"host": "attacker.example"}).status_code == 400
    assert c.post("fhir/import", content=b"x" * 1100001).status_code == 413
    assert c.get("me").headers["x-content-type-options"] == "nosniff"
