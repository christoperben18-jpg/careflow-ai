from uuid import uuid4

from app.db import ROOT
from app.main import app
from app.workflow import process
from test_workflow import login, send


def test_example_calculation():
    assert app
    from app.benefits import Values, estimate

    values = Values(allowed=8000, deductible=2000, met=1500, coinsurance=20, oop=3500)
    result = estimate(values)
    assert result["applied_deductible"] == 500
    assert result["coinsurance_before_cap"] == 1500
    assert result["patient"] == 2000
    assert result["insurer"] == 6000


def test_review_and_scope():
    north = login("admin@north.test")
    south = login("admin@south.test")
    viewer = login("viewer@south.test")
    p = north.get("patients?q=N-DEMO-001").json()["items"][0]["id"]
    other = north.get("patients?q=N-DEMO-003").json()["items"][0]["id"]
    data = (ROOT / "fixtures/synthetic/insurance_benefits.txt").read_bytes()
    data += f"\nTest record: {uuid4()}\n".encode()
    mismatch = send(north, other, "wrong-patient-benefits.txt", data)
    assert mismatch.status_code == 201
    process((north.get("me").json()["tenant_id"], mismatch.json()["id"], False))
    assert (
        north.get(f"patients/{other}/benefits/{mismatch.json()['id']}").status_code
        == 422
    )
    response = send(north, p, "insurance_benefits.txt", data)
    assert response.status_code == 201, response.text
    d = response.json()["id"]
    tenant = north.get("me").json()["tenant_id"]
    process((tenant, d, False))
    assert (
        north.post(
            f"reviews/{d}/decision",
            json={"decision": "approved", "expected_version": 1},
        ).status_code
        == 409
    )
    path = f"patients/{p}/benefits/{d}"
    draft = north.get(path)
    assert draft.status_code == 200, draft.text
    assert draft.json()["status"] == "draft"
    assert draft.json()["estimate"] is None
    assert draft.json()["citations"]["allowed"]["quote"].endswith("$8000")
    assert south.get(path).status_code == 404
    body = {"expected_version": 0, "values": draft.json()["values"]}
    assert south.post(path + "/review", json=body).status_code == 404
    assert north.post(path + "/review", json={"expected_version": 0}).status_code == 422
    approved = north.post(path + "/review", json=body)
    assert approved.status_code == 200, approved.text
    assert approved.json()["estimate"]["patient"] == 2000
    assert north.post(path + "/review", json=body).status_code == 409
    assert north.get(path).json()["reviewer_id"]
    assert north.get(f"documents/{d}").json()["status"] == "benefits_reviewed"
    assert not any(
        item["id"] == d for item in north.get("reviews?status=pending").json()["items"]
    )
    assert viewer.post(path + "/review", json=body).status_code == 403
