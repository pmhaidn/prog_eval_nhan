"""Research/experiment tables shared by the platforms.

Call :func:`build_research_models(Base)` once in the project's database module.
User ids are stored as strings without FK so the module works with any user
table (String or Integer primary keys).

Tables
------
study_courses        course / class section of an experiment
study_enrollments    user <-> course, study_group (EXPERIMENTAL|CONTROL), round
consent_records      informed-consent decisions (append-only, versioned)
event_logs           raw time-stamped interaction events (learning analytics)
llm_interaction_logs every prompt/response sent to an LLM (or template fallback)
audit_logs           who changed what (HITL decisions, overrides, enrolments)
"""
from __future__ import annotations

import json
import os
from types import SimpleNamespace
from typing import Any, Dict, Optional

from sqlalchemy import (Boolean, Column, DateTime, Float, Index, Integer, String, Text,
                        UniqueConstraint)

from .config import utcnow

GROUP_EXPERIMENTAL = "EXPERIMENTAL"
GROUP_CONTROL = "CONTROL"
VALID_GROUPS = (GROUP_EXPERIMENTAL, GROUP_CONTROL)

CONSENT_VERSION = os.getenv("CONSENT_VERSION", "v1.0")
DEFAULT_CONSENT_TEXT = (
    "PHIẾU ĐỒNG THUẬN THAM GIA NGHIÊN CỨU\n\n"
    "Bạn được mời tham gia một nghiên cứu khoa học giáo dục thuộc luận án tiến sĩ. "
    "Hệ thống sẽ ghi lại dữ liệu học tập của bạn (bài nộp, thời gian thao tác, kết quả kiểm tra, "
    "trả lời phiếu khảo sát, tương tác với trợ lý AI) để phục vụ phân tích.\n\n"
    "• Dữ liệu được mã hóa bằng mã nghiên cứu, không công bố họ tên.\n"
    "• Việc tham gia là tự nguyện; từ chối hoặc rút lui không ảnh hưởng đến điểm học phần.\n"
    "• Bạn có thể rút lại đồng thuận bất kỳ lúc nào trong mục Đồng thuận nghiên cứu; "
    "dữ liệu của bạn sẽ bị loại khỏi các tệp xuất phục vụ nghiên cứu.\n"
    "• Liên hệ nghiên cứu sinh hoặc giảng viên phụ trách nếu có thắc mắc."
)


def consent_text() -> str:
    path = os.getenv("CONSENT_TEXT_PATH")
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    return DEFAULT_CONSENT_TEXT


def build_research_models(Base) -> SimpleNamespace:
    class StudyCourse(Base):
        __tablename__ = "study_courses"
        id = Column(Integer, primary_key=True, autoincrement=True)
        code = Column(String(50), unique=True, nullable=False, index=True)
        name = Column(String(255), nullable=False)
        term = Column(String(50), nullable=True)
        instructor_id = Column(String(64), nullable=True, index=True)
        created_at = Column(DateTime, default=utcnow)

    class StudyEnrollment(Base):
        __tablename__ = "study_enrollments"
        __table_args__ = (UniqueConstraint("course_id", "user_id", name="uq_enroll_course_user"),)
        id = Column(Integer, primary_key=True, autoincrement=True)
        course_id = Column(Integer, nullable=False, index=True)
        user_id = Column(String(64), nullable=False, index=True)
        study_group = Column(String(20), nullable=False, default=GROUP_EXPERIMENTAL)
        experiment_round = Column(Integer, nullable=False, default=1)
        enrolled_at = Column(DateTime, default=utcnow)
        assigned_by = Column(String(64), nullable=True)

    class ConsentRecord(Base):
        __tablename__ = "consent_records"
        id = Column(Integer, primary_key=True, autoincrement=True)
        user_id = Column(String(64), nullable=False, index=True)
        consent_version = Column(String(20), nullable=False)
        granted = Column(Boolean, nullable=False)
        decided_at = Column(DateTime, default=utcnow, nullable=False)

    class EventLog(Base):
        __tablename__ = "event_logs"
        __table_args__ = (Index("ix_event_user_ts", "user_id", "server_ts"),)
        id = Column(Integer, primary_key=True, autoincrement=True)
        user_id = Column(String(64), nullable=False, index=True)
        session_id = Column(String(64), nullable=True, index=True)
        event_type = Column(String(64), nullable=False, index=True)
        object_id = Column(String(128), nullable=True, index=True)  # task / node / course item
        server_ts = Column(DateTime, default=utcnow, nullable=False)
        client_ts = Column(String(40), nullable=True)
        payload = Column(Text, nullable=True)

    class LLMInteractionLog(Base):
        __tablename__ = "llm_interaction_logs"
        id = Column(Integer, primary_key=True, autoincrement=True)
        user_id = Column(String(64), nullable=True, index=True)
        agent_role = Column(String(64), nullable=False)
        object_id = Column(String(128), nullable=True)
        user_message = Column(Text, nullable=True)
        system_prompt = Column(Text, nullable=True)
        response = Column(Text, nullable=True)
        provider = Column(String(100), nullable=True)
        model = Column(String(100), nullable=True)
        latency_ms = Column(Integer, nullable=True)
        fallback = Column(Boolean, default=False)
        blocked = Column(Boolean, default=False)
        block_reason = Column(String(255), nullable=True)
        error = Column(String(255), nullable=True)
        created_at = Column(DateTime, default=utcnow, index=True)

    class AuditLog(Base):
        __tablename__ = "audit_logs"
        id = Column(Integer, primary_key=True, autoincrement=True)
        actor_id = Column(String(64), nullable=True, index=True)
        action = Column(String(64), nullable=False, index=True)
        target_type = Column(String(64), nullable=True)
        target_id = Column(String(128), nullable=True)
        before_json = Column(Text, nullable=True)
        after_json = Column(Text, nullable=True)
        reason = Column(Text, nullable=True)
        created_at = Column(DateTime, default=utcnow, index=True)

    return SimpleNamespace(StudyCourse=StudyCourse, StudyEnrollment=StudyEnrollment,
                           ConsentRecord=ConsentRecord, EventLog=EventLog,
                           LLMInteractionLog=LLMInteractionLog, AuditLog=AuditLog)


# ------------------------------------------------------------------ helpers
def _dump(v: Any) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, str):
        return v[:20000]
    return json.dumps(v, ensure_ascii=False, default=str)[:20000]


def log_event(db, M, user_id: str, event_type: str, object_id: Optional[str] = None,
              payload: Any = None, session_id: Optional[str] = None, client_ts: Optional[str] = None,
              commit: bool = True):
    ev = M.EventLog(user_id=str(user_id), event_type=event_type[:64], object_id=object_id,
                    payload=_dump(payload), session_id=session_id, client_ts=client_ts)
    db.add(ev)
    if commit:
        db.commit()
    return ev


def log_llm(db, M, user_id: Optional[str], agent_role: str, result, user_message: str = "",
            system_prompt: str = "", object_id: Optional[str] = None, commit: bool = True):
    rec = M.LLMInteractionLog(user_id=str(user_id) if user_id else None, agent_role=agent_role,
                              object_id=object_id, user_message=_dump(user_message),
                              system_prompt=_dump(system_prompt), response=_dump(result.text),
                              provider=result.provider, model=result.model, latency_ms=result.latency_ms,
                              fallback=result.fallback, blocked=result.blocked,
                              block_reason=result.block_reason, error=result.error)
    db.add(rec)
    if commit:
        db.commit()
    return rec


def audit(db, M, actor_id: Optional[str], action: str, target_type: str = "", target_id: Any = None,
          before: Any = None, after: Any = None, reason: Optional[str] = None, commit: bool = True):
    rec = M.AuditLog(actor_id=str(actor_id) if actor_id else None, action=action, target_type=target_type,
                     target_id=str(target_id) if target_id is not None else None,
                     before_json=_dump(before), after_json=_dump(after), reason=reason)
    db.add(rec)
    if commit:
        db.commit()
    return rec


def latest_consent(db, M, user_id: str):
    return (db.query(M.ConsentRecord).filter(M.ConsentRecord.user_id == str(user_id))
            .order_by(M.ConsentRecord.decided_at.desc(), M.ConsentRecord.id.desc()).first())


def has_consent(db, M, user_id: str) -> bool:
    rec = latest_consent(db, M, user_id)
    return bool(rec and rec.granted)


def consenting_user_ids(db, M) -> set:
    rows = db.query(M.ConsentRecord).order_by(M.ConsentRecord.decided_at, M.ConsentRecord.id).all()
    state: Dict[str, bool] = {}
    for r in rows:
        state[r.user_id] = bool(r.granted)
    return {u for u, g in state.items() if g}


def enrollment_of(db, M, user_id: str):
    return (db.query(M.StudyEnrollment).filter(M.StudyEnrollment.user_id == str(user_id))
            .order_by(M.StudyEnrollment.enrolled_at.desc(), M.StudyEnrollment.id.desc()).first())


def study_group_of(db, M, user_id: str) -> Optional[str]:
    e = enrollment_of(db, M, user_id)
    return e.study_group if e else None


def adaptation_enabled(db, M, user_id: str) -> bool:
    """False for CONTROL-group students: the system must log but not intervene."""
    return study_group_of(db, M, user_id) != GROUP_CONTROL
