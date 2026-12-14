"""Portable checks on migration DDL. PostgreSQL CI covers the actual dialect."""

import ast
import sqlite3
import unittest
from pathlib import Path


class IdentitySchema(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("PRAGMA foreign_keys=ON")
        migration = Path("services/api/alembic/versions/001_identity.py")
        for node in ast.walk(ast.parse(migration.read_text())):
            if isinstance(node, ast.Constant) and str(node.value).startswith(
                "CREATE TABLE"
            ):
                self.db.execute(node.value)
        self.db.executescript("""
            INSERT INTO organizations(id,name) VALUES ('a','North'),('b','South');
            INSERT INTO users(id,email,password_hash) VALUES ('u','demo@test','unused');
            INSERT INTO memberships(id,user_id,tenant_id,role) VALUES ('m','u','a','admin');
        """)

    def test_session_scope(self):
        sql = """INSERT INTO sessions(id,token_hash,membership_id,tenant_id,expires_at)
                 VALUES ('s','hash','m',?,CURRENT_TIMESTAMP)"""
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(sql, ("b",))
        self.db.execute(sql, ("a",))
        self.db.execute("DELETE FROM memberships")
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM sessions").fetchone(), (0,)
        )

    def test_role(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE memberships SET role='unknown'")


if __name__ == "__main__":
    unittest.main()
