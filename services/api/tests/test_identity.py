import os

from app.main import app, cookie
from app.seed import seed
from fastapi.testclient import TestClient

prefix = "https://localhost/api/v1/"
password = os.environ["DEMO_PASSWORD"]


def test_boundary():
    # Run on an isolated, migrated database with matching demo credentials.
    seed(password)
    seed(password)
    clients = []
    for email in ("admin@north.test", "viewer@south.test", "reviewer@north.test"):
        c = TestClient(app, base_url=prefix)
        assert c.get("me").status_code == 401
        data = {"email": email, "password": password}
        assert c.post("login", json=data).status_code == 403
        c.headers.update({"X-CareFlow": "1"})
        assert c.post("login", json=dict(data, password="wrong")).status_code == 401
        response = c.post("login", json=data)
        assert response.status_code == 200
        for flag in ("secure", "httponly", "samesite=strict"):
            assert flag in response.headers["set-cookie"].lower()
        clients.append((c, c.get("me").json()["tenant_id"]))
    (admin, north), (viewer, south), (reviewer, same) = clients
    assert north == same != south
    assert admin.get(f"organizations/{north}").status_code == 200
    assert reviewer.get(f"organizations/{north}").status_code == 403
    assert viewer.get(f"organizations/{south}").status_code == 403
    for client, own, other in ((admin, north, south), (viewer, south, north)):
        client.headers.update({"X-Tenant-ID": other})
        assert client.get("me").json()["tenant_id"] == own
        assert client.get(f"organizations/{other}").status_code == 404
        token = client.cookies[cookie]
        assert client.post("logout").status_code == 200
        assert (
            client.get("me", headers={"Cookie": f"{cookie}={token}"}).status_code == 401
        )


def test_postgres_boundary():
    from uuid import uuid4

    import pytest
    from app.db import engine
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    with engine.connect() as db:
        assert db.scalar(text("SELECT '[1,2]'::vector <-> '[1,2]'::vector")) == 0
        assert db.scalar(text("SELECT count(DISTINCT tenant_id) FROM memberships")) == 2
        pair = db.execute(
            text("""
            SELECT m.id, o.id FROM memberships m
            JOIN organizations o ON o.id <> m.tenant_id LIMIT 1
        """)
        ).one()
        with pytest.raises(IntegrityError) as error:
            db.execute(
                text("""
                INSERT INTO sessions (id, token_hash, membership_id, tenant_id, expires_at)
                VALUES (:id, :token, :member, :tenant, CURRENT_TIMESTAMP)
            """),
                {
                    "id": uuid4(),
                    "token": uuid4().hex,
                    "member": pair[0],
                    "tenant": pair[1],
                },
            )
        assert error.value.orig.sqlstate == "23503"
