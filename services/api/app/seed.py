import os
from uuid import NAMESPACE_DNS, uuid5

from argon2 import PasswordHasher
from sqlalchemy import text

from app.db import engine

ACCOUNTS = [
    ("North", "admin"),
    ("North", "reviewer"),
    ("South", "viewer"),
    ("South", "admin"),
]


def seed(password: str):
    if len(password) < 16:
        raise ValueError("Use at least 16 characters")
    with engine.begin() as db:
        for name, role in ACCOUNTS:
            email = f"{role}@{name.lower()}.test"
            params = {
                "name": name,
                "role": role,
                "email": email,
                "tenant": uuid5(NAMESPACE_DNS, name + ".test"),
                "uid": uuid5(NAMESPACE_DNS, email),
                "mid": uuid5(NAMESPACE_DNS, "membership." + email),
                "hashed": PasswordHasher().hash(password),
            }
            db.execute(
                text("""INSERT INTO organizations(id,name) VALUES (:tenant,:name)
                ON CONFLICT(id) DO NOTHING"""),
                params,
            )
            db.execute(
                text("""INSERT INTO users(id,email,password_hash)
                VALUES (:uid,:email,:hashed) ON CONFLICT(id) DO NOTHING"""),
                params,
            )
            db.execute(
                text("""INSERT INTO memberships(id,user_id,tenant_id,role)
                VALUES (:mid,:uid,:tenant,:role) ON CONFLICT(id) DO NOTHING"""),
                params,
            )


if __name__ == "__main__":
    seed(os.environ["DEMO_PASSWORD"])
    from app.demo import populate

    populate()

    from app.demo import clinical_examples

    clinical_examples()
