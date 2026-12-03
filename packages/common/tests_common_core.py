"""Tests for security, export and the research router (python -m unittest packages.common.tests_common_core)."""
import hashlib
import os
import tempfile
import unittest

os.environ.setdefault("APP_SECRET_KEY", "test-secret-key-for-unit-tests-only")

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool

from packages.common import llm_gateway, research_export as rx, security
from packages.common.research_models import adaptation_enabled, build_research_models
from packages.common.research_router import build_research_router


class SecurityTests(unittest.TestCase):
    def test_hash_roundtrip(self):
        h = security.hash_password("Correct-Horse-1")
        self.assertTrue(h.startswith("scrypt$"))
        self.assertTrue(security.verify_password("Correct-Horse-1", h))
        self.assertFalse(security.verify_password("wrong", h))
        self.assertNotEqual(h, security.hash_password("Correct-Horse-1"))

    def test_legacy_sha256(self):
        legacy = hashlib.sha256(b"student123").hexdigest()
        self.assertTrue(security.verify_password("student123", legacy))
        self.assertTrue(security.needs_rehash(legacy))

    def test_token(self):
        t = security.create_token("u1", "teacher")
        c = security.decode_token(t)
        self.assertEqual(c["sub"], "u1")
        self.assertEqual(c["role"], "instructor")
        self.assertIsNone(security.decode_token(t + "x"))


class ExportTests(unittest.TestCase):
    def test_csv_escaping_and_injection(self):
        text = rx.to_csv([{"id": "u1", "name": "Nguyễn, Văn A", "f": "=HYPERLINK(1)", "n": -3}],
                         ["id", "name", "f", "n"], pseudonymize_columns=["id"])
        self.assertTrue(text.startswith("\ufeff"))
        line = text.splitlines()[1]
        self.assertIn('"Nguyễn, Văn A"', line)
        self.assertIn("'=HYPERLINK(1)", line)
        self.assertIn("P-", line)
        self.assertNotIn("u1,", line)

    def test_pseudonym_stable(self):
        self.assertEqual(rx.pseudonymize("abc"), rx.pseudonymize("abc"))
        self.assertNotEqual(rx.pseudonymize("abc"), rx.pseudonymize("abd"))


class LLMTests(unittest.TestCase):
    def test_fallback_without_key(self):
        old = os.environ.pop("LLM_API_KEY", None)
        try:
            r = llm_gateway.chat([{"role": "user", "content": "hi"}], fallback="mẫu")
            self.assertTrue(r.fallback)
            self.assertEqual(r.text, "mẫu")
        finally:
            if old:
                os.environ["LLM_API_KEY"] = old


class RouterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Base = declarative_base()
        cls.M = build_research_models(Base)
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        cls.Session = sessionmaker(bind=engine)
        users = {"s1": {"id": "s1", "role": "student"}, "s2": {"id": "s2", "role": "student"},
                 "t1": {"id": "t1", "role": "instructor"}}
        optional_user, current_user, require_roles = security.make_auth(lambda uid: users.get(uid))

        def get_db():
            db = cls.Session()
            try:
                yield db
            finally:
                db.close()
        app = FastAPI()
        app.include_router(build_research_router(get_db, cls.M, current_user, require_roles))
        cls.client = TestClient(app)
        cls.h = {u: {"Authorization": "Bearer " + security.create_token(u, users[u]["role"])} for u in users}

    def test_flow(self):
        c, h = self.client, self.h
        self.assertEqual(c.get("/api/study/consent").status_code, 401)
        self.assertTrue(c.get("/api/study/consent", headers=h["s1"]).json()["needs_decision"])
        c.post("/api/study/consent", json={"granted": True}, headers=h["s1"])
        c.post("/api/study/consent", json={"granted": False}, headers=h["s2"])
        self.assertFalse(c.get("/api/study/consent", headers=h["s1"]).json()["needs_decision"])
        self.assertEqual(c.post("/api/study/courses", json={"code": "C1", "name": "X"}, headers=h["s1"]).status_code, 403)
        cid = c.post("/api/study/courses", json={"code": "C1", "name": "Lập trình"}, headers=h["t1"]).json()["id"]
        r = c.post("/api/study/enrollments/auto-assign", json={"course_id": cid, "user_ids": ["s1", "s2"], "seed": 7},
                   headers=h["t1"]).json()
        self.assertEqual(sorted(r["assigned"].values()), ["CONTROL", "EXPERIMENTAL"])
        db = self.Session()
        ctrl = [u for u, g in r["assigned"].items() if g == "CONTROL"][0]
        self.assertFalse(adaptation_enabled(db, self.M, ctrl))
        db.close()
        c.post("/api/study/events", json={"events": [{"event_type": "edit", "payload": {"n": 1}}]}, headers=h["s1"])
        c.post("/api/study/events", json={"events": [{"event_type": "edit"}]}, headers=h["s2"])
        csv_text = c.get("/api/study/export/events.csv", headers=h["t1"]).text
        self.assertEqual(len(csv_text.strip().splitlines()), 2)  # header + s1 only (s2 declined)
        self.assertNotIn("s1", csv_text.splitlines()[1].split(",")[1])


if __name__ == "__main__":
    unittest.main()
