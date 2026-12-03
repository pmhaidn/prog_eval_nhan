# -*- coding: utf-8 -*-
"""Shared test bootstrap: isolated temp DATA_DIR / DB (never the repo's prog_eval_production.db)."""
import os
import sys
import tempfile

if not os.environ.get("_PROG_EVAL_TEST_DATA_DIR"):
    os.environ["_PROG_EVAL_TEST_DATA_DIR"] = tempfile.mkdtemp(prefix="prog_eval_test_")
os.environ["APP_ENV"] = "test"
os.environ["DATA_DIR"] = os.environ["_PROG_EVAL_TEST_DATA_DIR"]
os.environ.pop("DATABASE_URL", None)
os.environ.pop("LLM_API_KEY", None)
os.environ.pop("SEED_DEMO_DATA", None)
os.environ["LLM_BASE_URL"] = "https://llm.invalid/v1"
os.environ["APP_SECRET_KEY"] = "unit-test-secret-key-0123456789abcdef0123456789"
os.environ["RESEARCH_PSEUDONYM_KEY"] = "unit-test-pseudonym-key"
os.environ["ADMIN_USERNAME"] = "admin_test"
os.environ["ADMIN_PASSWORD"] = "Admin-Test-Pass-2026"
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from fastapi.testclient import TestClient  # noqa: E402

from packages.common import security  # noqa: E402
from packages.eval_engine import database as dbm  # noqa: E402
from packages.eval_engine.db_seeder import seed_database  # noqa: E402
import run_prog_eval_app  # noqa: E402

assert dbm.DATABASE_URL.startswith("sqlite:///") and os.environ["DATA_DIR"].replace("\\", "/") in dbm.DATABASE_URL, dbm.DATABASE_URL

app = run_prog_eval_app.app
PASSWORD = "Student-Pass-2026"

dbm.init_db()
seed_database()
_client = TestClient(app)


def client() -> TestClient:
    return _client


def ensure_user(user_id: str, role: str = "student", full_name: str = None, password: str = PASSWORD) -> None:
    db = dbm.SessionLocal()
    try:
        if not db.query(dbm.User).filter(dbm.User.id == user_id).first():
            db.add(dbm.User(id=user_id, username=user_id, full_name=full_name or f"Người dùng {user_id}", role=role,
                            password_hash=security.hash_password(password)))
            db.commit()
    finally:
        db.close()


def headers(user_id: str, role: str = "student") -> dict:
    ensure_user(user_id, role)
    return {"Authorization": "Bearer " + security.create_token(user_id, role, project_root=run_prog_eval_app.PROJECT_ROOT)}


def consent(user_id: str, granted: bool = True) -> None:
    r = _client.post("/api/study/consent", json={"granted": granted}, headers=headers(user_id))
    assert r.status_code == 200, r.text


def post_events(user_id: str, events: list) -> None:
    r = _client.post("/api/study/events", json={"session_id": "s-test", "events": events}, headers=headers(user_id))
    assert r.status_code == 200, r.text


def add_llm_response(user_id: str, task_id: str, response: str) -> None:
    db = dbm.SessionLocal()
    try:
        db.add(dbm.RM.LLMInteractionLog(user_id=user_id, agent_role="scaffolding_agent", object_id=task_id,
                                        response=response, provider="test", model="test"))
        db.commit()
    finally:
        db.close()


def challenge_answers(challenge_id: str) -> dict:
    """Read the server-side accepted answers (tests only)."""
    import json
    db = dbm.SessionLocal()
    try:
        rec = db.query(dbm.CodeTracingChallenge).filter(dbm.CodeTracingChallenge.id == challenge_id).first()
        spec = json.loads(rec.questions_json)
        return {q["id"]: q["accepted"][0] for q in spec["questions"]}
    finally:
        db.close()
