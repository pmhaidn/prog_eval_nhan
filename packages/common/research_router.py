"""FastAPI router for experiment operations shared by the platforms.

Mount with::

    from packages.common.research_router import build_research_router
    app.include_router(build_research_router(get_db, RM, current_user, require_roles,
                                             list_users=lambda db: [...]))

Endpoints (prefix /api/study)
-----------------------------
GET  /consent                 consent text + my latest decision
POST /consent                 {granted: bool}
GET  /me                      my enrollment / group
POST /events                  batch raw events from the browser (current user only)
GET  /courses                 (staff) list courses
POST /courses                 (staff) create course
GET  /enrollments             (staff) list enrollments (?course_id=)
POST /enrollments             (staff) enrol / move a user {course_id, user_id, study_group, experiment_round}
POST /enrollments/auto-assign (staff) balanced random assignment of unassigned users in a course
GET  /export/events.csv       (staff) pseudonymised raw event log of consenting users
GET  /export/llm.csv          (staff) pseudonymised LLM interaction log of consenting users
GET  /export/consent.csv      (staff) consent decisions (pseudonymised)
GET  /export/enrollments.csv  (staff) pseudonymised groups
GET  /audit                   (admin) last audit records
"""
from __future__ import annotations

import json
import random
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from . import research_export as rx
from .research_models import (CONSENT_VERSION, GROUP_CONTROL, GROUP_EXPERIMENTAL, VALID_GROUPS, audit,
                              consent_text, consenting_user_ids, enrollment_of, latest_consent)

MAX_EVENTS_PER_BATCH = 200
MAX_PAYLOAD_CHARS = 4000


class ConsentIn(BaseModel):
    granted: bool


class EventIn(BaseModel):
    event_type: str = Field(..., max_length=64)
    object_id: Optional[str] = Field(None, max_length=128)
    client_ts: Optional[str] = Field(None, max_length=40)
    payload: Optional[Dict[str, Any]] = None


class EventBatchIn(BaseModel):
    session_id: Optional[str] = Field(None, max_length=64)
    events: List[EventIn]


class CourseIn(BaseModel):
    code: str = Field(..., max_length=50)
    name: str = Field(..., max_length=255)
    term: Optional[str] = Field(None, max_length=50)


class EnrollmentIn(BaseModel):
    course_id: int
    user_id: str = Field(..., max_length=64)
    study_group: str = GROUP_EXPERIMENTAL
    experiment_round: int = 1


class AutoAssignIn(BaseModel):
    course_id: int
    user_ids: List[str]
    experiment_round: int = 1
    seed: Optional[int] = None


def build_research_router(get_db: Callable, M, current_user: Callable, require_roles: Callable,
                          allowed_event_types: Optional[set] = None) -> APIRouter:
    r = APIRouter(prefix="/api/study", tags=["Nghiên cứu & Thực nghiệm"])
    staff = require_roles("instructor", "admin")
    admin = require_roles("admin")

    @r.get("/consent")
    def get_consent(user=Depends(current_user), db=Depends(get_db)):
        rec = latest_consent(db, M, user.id)
        return {"version": CONSENT_VERSION, "text": consent_text(),
                "decision": None if rec is None else {"granted": rec.granted, "version": rec.consent_version,
                                                      "decided_at": rec.decided_at.isoformat()},
                "needs_decision": rec is None or rec.consent_version != CONSENT_VERSION}

    @r.post("/consent")
    def post_consent(body: ConsentIn, user=Depends(current_user), db=Depends(get_db)):
        rec = M.ConsentRecord(user_id=str(user.id), consent_version=CONSENT_VERSION, granted=body.granted)
        db.add(rec)
        audit(db, M, user.id, "CONSENT_GRANTED" if body.granted else "CONSENT_DECLINED_OR_WITHDRAWN",
              "user", user.id, after={"version": CONSENT_VERSION}, commit=False)
        db.commit()
        return {"success": True, "granted": body.granted, "version": CONSENT_VERSION}

    @r.get("/me")
    def me(user=Depends(current_user), db=Depends(get_db)):
        e = enrollment_of(db, M, user.id)
        return {"user_id": user.id, "role": user.role,
                "enrollment": None if not e else {"course_id": e.course_id, "study_group": e.study_group,
                                                  "experiment_round": e.experiment_round}}

    @r.post("/events")
    def post_events(body: EventBatchIn, user=Depends(current_user), db=Depends(get_db)):
        if len(body.events) > MAX_EVENTS_PER_BATCH:
            raise HTTPException(413, f"Tối đa {MAX_EVENTS_PER_BATCH} sự kiện mỗi lần gửi.")
        n = 0
        for ev in body.events:
            if allowed_event_types and ev.event_type not in allowed_event_types:
                continue
            payload = json.dumps(ev.payload or {}, ensure_ascii=False)[:MAX_PAYLOAD_CHARS]
            db.add(M.EventLog(user_id=str(user.id), session_id=body.session_id, event_type=ev.event_type,
                              object_id=ev.object_id, client_ts=ev.client_ts, payload=payload))
            n += 1
        db.commit()
        return {"success": True, "stored": n}

    @r.get("/courses")
    def list_courses(user=Depends(staff), db=Depends(get_db)):
        return [{"id": c.id, "code": c.code, "name": c.name, "term": c.term, "instructor_id": c.instructor_id}
                for c in db.query(M.StudyCourse).order_by(M.StudyCourse.id).all()]

    @r.post("/courses")
    def create_course(body: CourseIn, user=Depends(staff), db=Depends(get_db)):
        if db.query(M.StudyCourse).filter(M.StudyCourse.code == body.code).first():
            raise HTTPException(409, "Mã học phần đã tồn tại.")
        c = M.StudyCourse(code=body.code, name=body.name, term=body.term, instructor_id=str(user.id))
        db.add(c)
        db.commit()
        audit(db, M, user.id, "COURSE_CREATE", "course", c.id, after=body.model_dump())
        return {"success": True, "id": c.id}

    @r.get("/enrollments")
    def list_enrollments(course_id: Optional[int] = Query(None), user=Depends(staff), db=Depends(get_db)):
        q = db.query(M.StudyEnrollment)
        if course_id is not None:
            q = q.filter(M.StudyEnrollment.course_id == course_id)
        return [{"id": e.id, "course_id": e.course_id, "user_id": e.user_id, "study_group": e.study_group,
                 "experiment_round": e.experiment_round, "enrolled_at": e.enrolled_at.isoformat()}
                for e in q.order_by(M.StudyEnrollment.id).all()]

    def _upsert(db, actor, course_id, user_id, group, rnd):
        if group not in VALID_GROUPS:
            raise HTTPException(422, f"study_group phải thuộc {VALID_GROUPS}.")
        if not db.query(M.StudyCourse).filter(M.StudyCourse.id == course_id).first():
            raise HTTPException(404, "Không tìm thấy học phần.")
        e = (db.query(M.StudyEnrollment).filter(M.StudyEnrollment.course_id == course_id,
                                                M.StudyEnrollment.user_id == str(user_id)).first())
        before = None if not e else {"study_group": e.study_group, "experiment_round": e.experiment_round}
        if e is None:
            e = M.StudyEnrollment(course_id=course_id, user_id=str(user_id))
            db.add(e)
        e.study_group, e.experiment_round, e.assigned_by = group, rnd, str(actor)
        audit(db, M, actor, "ENROLLMENT_SET", "enrollment", f"{course_id}:{user_id}", before=before,
              after={"study_group": group, "experiment_round": rnd}, commit=False)
        return e

    @r.post("/enrollments")
    def enroll(body: EnrollmentIn, user=Depends(staff), db=Depends(get_db)):
        _upsert(db, user.id, body.course_id, body.user_id, body.study_group.upper(), body.experiment_round)
        db.commit()
        return {"success": True}

    @r.post("/enrollments/auto-assign")
    def auto_assign(body: AutoAssignIn, user=Depends(staff), db=Depends(get_db)):
        ids = list(dict.fromkeys(map(str, body.user_ids)))
        rng = random.Random(body.seed)
        rng.shuffle(ids)
        result = {}
        for i, uid in enumerate(ids):
            grp = GROUP_EXPERIMENTAL if i % 2 == 0 else GROUP_CONTROL
            _upsert(db, user.id, body.course_id, uid, grp, body.experiment_round)
            result[uid] = grp
        db.commit()
        return {"success": True, "assigned": result, "seed": body.seed}

    def _rows(model, cols):
        return lambda db: [{c: getattr(o, c) for c in cols} for o in db.query(model).order_by(model.id).all()]

    @r.get("/export/events.csv")
    def export_events(user=Depends(staff), db=Depends(get_db)):
        ok = consenting_user_ids(db, M)
        cols = ["id", "user_id", "session_id", "event_type", "object_id", "server_ts", "client_ts", "payload"]
        rows = [x for x in _rows(M.EventLog, cols)(db) if x["user_id"] in ok]
        audit(db, M, user.id, "EXPORT_EVENTS", "export", None, after={"rows": len(rows)})
        return rx.csv_response(rx.to_csv(rows, cols, pseudonymize_columns=["user_id"]), "event_log.csv")

    @r.get("/export/llm.csv")
    def export_llm(user=Depends(staff), db=Depends(get_db)):
        ok = consenting_user_ids(db, M)
        cols = ["id", "user_id", "agent_role", "object_id", "user_message", "response", "provider", "model",
                "latency_ms", "fallback", "blocked", "block_reason", "created_at"]
        rows = [x for x in _rows(M.LLMInteractionLog, cols)(db) if x["user_id"] in ok]
        audit(db, M, user.id, "EXPORT_LLM", "export", None, after={"rows": len(rows)})
        return rx.csv_response(rx.to_csv(rows, cols, pseudonymize_columns=["user_id"]), "llm_interactions.csv")

    @r.get("/export/consent.csv")
    def export_consent(user=Depends(staff), db=Depends(get_db)):
        cols = ["id", "user_id", "consent_version", "granted", "decided_at"]
        return rx.csv_response(rx.to_csv(_rows(M.ConsentRecord, cols)(db), cols, pseudonymize_columns=["user_id"]),
                               "consent_records.csv")

    @r.get("/export/enrollments.csv")
    def export_enrollments(user=Depends(staff), db=Depends(get_db)):
        ok = consenting_user_ids(db, M)
        cols = ["id", "course_id", "user_id", "study_group", "experiment_round", "enrolled_at"]
        rows = [x for x in _rows(M.StudyEnrollment, cols)(db) if x["user_id"] in ok]
        return rx.csv_response(rx.to_csv(rows, cols, pseudonymize_columns=["user_id"]), "enrollments.csv")

    @r.get("/audit")
    def get_audit(limit: int = Query(200, le=2000), user=Depends(admin), db=Depends(get_db)):
        rows = db.query(M.AuditLog).order_by(M.AuditLog.id.desc()).limit(limit).all()
        return [{"id": a.id, "actor_id": a.actor_id, "action": a.action, "target_type": a.target_type,
                 "target_id": a.target_id, "before": a.before_json, "after": a.after_json, "reason": a.reason,
                 "created_at": a.created_at.isoformat()} for a in rows]

    return r
