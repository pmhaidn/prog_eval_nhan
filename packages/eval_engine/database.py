# -*- coding: utf-8 -*-
"""
DATABASE & ORM MODELS
Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử (prog_eval_agent)
NCS Nguyễn Trọng Nhân - Luận án Tiến sĩ Sư phạm Tin học

DB location: ``config.database_url("prog_eval_production.db", PROJECT_ROOT)``
(DATABASE_URL wins, otherwise DATA_DIR/prog_eval_production.db, default ./data).
"""

import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy import (
    create_engine, Column, String, Integer, Float, Text, Boolean, DateTime, ForeignKey, inspect, text
)
from sqlalchemy.orm import declarative_base, sessionmaker

from packages.common import config
from packages.common.research_models import build_research_models

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_FILE_NAME = "prog_eval_production.db"
DATABASE_URL = config.database_url(DB_FILE_NAME, PROJECT_ROOT)

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

utcnow = config.utcnow


class User(Base):
    __tablename__ = "users"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String(64), unique=True, nullable=False, index=True)
    full_name = Column(String(128), nullable=False)
    role = Column(String(32), default="student")  # student | instructor | admin
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    must_change_password = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)


class ProgrammingTask(Base):
    __tablename__ = "programming_tasks"

    id = Column(String(64), primary_key=True)  # e.g. "TASK_ALGO_BINARY_SEARCH_ROTATED"
    title = Column(String(256), nullable=False)
    slug = Column(String(128), unique=True, nullable=False)
    category = Column(String(64), default="Algorithm")
    difficulty = Column(String(32), default="Medium")
    io_mode = Column(String(16), default="function")       # function | stdio
    function_name = Column(String(64), nullable=False)
    description = Column(Text, nullable=False)
    input_format = Column(Text, nullable=False)
    output_format = Column(Text, nullable=False)
    constraints = Column(Text, nullable=False)
    boilerplate_code = Column(Text, nullable=False)
    reference_solution = Column(Text, nullable=True)      # never sent to the browser
    standard_test_cases = Column(Text, default="[]")      # JSON list; items may carry "hidden": true
    edge_case_hints = Column(Text, default="[]")          # JSON list of hints
    hint_outline = Column(Text, default="{}")             # JSON {concept: [...], algorithm: [...]} (natural language)
    created_at = Column(DateTime, default=utcnow)


class TestCaseModel(Base):
    __tablename__ = "test_cases"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String(64), ForeignKey("programming_tasks.id"), nullable=False, index=True)
    test_type = Column(String(32), default="standard_sample")  # standard_sample, standard_hidden, custom_edge
    input_args = Column(Text, nullable=False)
    expected_output = Column(Text, nullable=False)
    is_edge_case = Column(Boolean, default=False)
    edge_description = Column(String(256), nullable=True)
    created_by = Column(String(64), default="system")
    created_at = Column(DateTime, default=utcnow)


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(String(64), primary_key=True,
                default=lambda: f"sub_{int(utcnow().timestamp())}_{uuid.uuid4().hex[:6]}")
    student_id = Column(String(64), nullable=False, index=True)
    student_name = Column(String(128), nullable=False)
    task_id = Column(String(64), ForeignKey("programming_tasks.id"), nullable=False, index=True)
    task_title = Column(String(256), nullable=False)
    code_snippet = Column(Text, nullable=False)
    language = Column(String(32), default="python")
    status = Column(String(32), default="submitted")
    attempt_number = Column(Integer, default=1)

    # Experiment snapshot at submission time
    course_id = Column(Integer, nullable=True)
    study_group = Column(String(20), nullable=True)
    experiment_round = Column(Integer, nullable=True)

    execution_time_ms = Column(Float, default=0.0)
    memory_kb = Column(Float, default=0.0)
    execution_json = Column(Text, default="{}")  # sandbox result (hidden cases redacted)

    standard_tests_passed = Column(Integer, default=0)
    standard_tests_total = Column(Integer, default=0)
    test_cases_passed_ratio = Column(Float, default=0.0)

    custom_edge_tests_created = Column(Integer, default=0)   # distinct, valid edge tests only
    custom_edge_cases = Column(Text, default="[]")
    edge_tests_passed = Column(Integer, default=0)
    edge_tests_total = Column(Integer, default=0)
    edge_tests_passed_ratio = Column(Float, default=0.0)

    is_edge_rule_triggered = Column(Boolean, default=False)
    rule_alerts = Column(Text, default="[]")

    rubric_scores = Column(Text, default="{}")      # AI (heuristic) scores D1..D6 - never edited by HITL
    rubric_evidence = Column(Text, default="{}")
    scoring_method = Column(String(32), default="heuristic_v1")
    overall_competency_tier = Column(String(32), default="DEVELOPING")

    # Server-side telemetry (computed from EventLog)
    student_self_edit_ratio = Column(Float, nullable=True)
    ai_similarity = Column(Float, default=0.0)
    typed_chars = Column(Integer, default=0)
    pasted_chars = Column(Integer, default=0)
    paste_events = Column(Integer, default=0)
    active_time_s = Column(Float, default=0.0)
    idle_gaps = Column(Integer, default=0)
    telemetry_json = Column(Text, default="{}")
    code_tracing_passed = Column(Boolean, default=False)
    code_tracing_challenge_id = Column(String(64), nullable=True)
    affective_state = Column(String(64), default="ENGAGED_FLOW")
    debug_duration_sec = Column(Float, default=0.0)   # server-side time on task
    pedagogical_explanation = Column(Text, nullable=True)

    created_at = Column(DateTime, default=utcnow)


class RunLog(Base):
    """Every /api/sandbox/run-tests call (code snapshot capped at 20 KB)."""
    __tablename__ = "run_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    task_id = Column(String(64), nullable=False, index=True)
    code_snapshot = Column(Text, nullable=False)
    status = Column(String(32), nullable=True)
    tests_passed = Column(Integer, default=0)
    tests_total = Column(Integer, default=0)
    pass_ratio = Column(Float, default=0.0)
    edge_tests_valid = Column(Integer, default=0)
    summary_json = Column(Text, default="{}")  # status/message + failed PUBLIC tests only
    created_at = Column(DateTime, default=utcnow, index=True)


class CodeTracingChallenge(Base):
    """Server-side challenge instance (expected answers never leave the server)."""
    __tablename__ = "code_tracing_challenges"

    id = Column(String(64), primary_key=True, default=lambda: f"trc_{uuid.uuid4().hex}")
    student_id = Column(String(64), nullable=False, index=True)
    task_id = Column(String(64), nullable=False, index=True)
    submission_id = Column(String(64), nullable=True)
    template_id = Column(String(64), nullable=True)
    questions_json = Column(Text, nullable=False)
    answered = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)


class CodeTracingLog(Base):
    __tablename__ = "code_tracing_logs"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    submission_id = Column(String(64), nullable=True, index=True)
    student_id = Column(String(64), nullable=False, index=True)
    task_id = Column(String(64), nullable=False)
    challenge_id = Column(String(64), nullable=False)
    passed = Column(Boolean, default=False)
    score_percent = Column(Float, default=0.0)
    answers_json = Column(Text, default="{}")
    feedback_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=utcnow)


class AffectiveLog(Base):
    __tablename__ = "affective_logs"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String(64), nullable=False, index=True)
    task_id = Column(String(64), nullable=False)
    affective_state = Column(String(64), default="ENGAGED_FLOW")
    debug_duration_sec = Column(Float, default=0.0)
    idle_hesitation_sec = Column(Float, default=0.0)
    consecutive_errors = Column(Integer, default=0)
    scaffolding_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class RuleAlertLog(Base):
    __tablename__ = "rule_alert_logs"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    submission_id = Column(String(64), nullable=True, index=True)
    student_id = Column(String(64), nullable=False, index=True)
    task_id = Column(String(64), nullable=False)
    rule_id = Column(String(64), nullable=False)
    severity = Column(String(32), nullable=False)
    intervention = Column(String(64), nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class RubricReview(Base):
    """HITL teacher review of one submission. AI scores on Submission stay untouched."""
    __tablename__ = "rubric_reviews"

    id = Column(Integer, primary_key=True, autoincrement=True)
    submission_id = Column(String(64), ForeignKey("submissions.id"), nullable=False, index=True)
    rater_id = Column(String(64), nullable=False, index=True)
    rater_role = Column(String(16), nullable=False)   # primary | secondary
    d1 = Column(Float, nullable=True)
    d2 = Column(Float, nullable=True)
    d3 = Column(Float, nullable=True)
    d4 = Column(Float, nullable=True)
    d5 = Column(Float, nullable=True)
    d6 = Column(Float, nullable=True)
    decision = Column(String(16), nullable=False)     # accept | adjust | reject
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, index=True)

    def scores(self):
        return {f"D{i}": getattr(self, f"d{i}") for i in range(1, 7)}


class LearnerCheckin(Base):
    """Student self-reported mood & perceived difficulty after coding/submission."""
    __tablename__ = "learner_checkins"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    task_id = Column(String(64), nullable=False, index=True)
    submission_id = Column(String(64), nullable=True, index=True)
    mood = Column(Integer, nullable=False)                  # 1=Frustrated/Tired, 2=Confused, 3=Normal, 4=Engaged
    perceived_difficulty = Column(Integer, nullable=True)   # 1=Easy, 2=Just right, 3=Hard
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, index=True)


class CareNote(Base):
    """Instructor HITL care intervention log for at-risk / struggling students."""
    __tablename__ = "care_notes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    author_id = Column(String(64), nullable=False)
    kind = Column(String(32), default="talk")               # talk | message | meet | support | other
    note = Column(Text, nullable=False)
    risk_level_at_note = Column(String(16), default="amber")  # red | amber | green
    created_at = Column(DateTime, default=utcnow, index=True)


class SurveyResponse(Base):
    """3-wave experimental survey responses (T0, T1, T2) for SPSS/SmartPLS."""
    __tablename__ = "survey_responses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    wave = Column(String(8), nullable=False, index=True)     # T0 | T1 | T2
    answers_json = Column(Text, default="{}")
    scores_json = Column(Text, default="{}")
    alerts_json = Column(Text, default="[]")
    submitted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow)


class SkillMastery(Base):
    """Algorithmic skill mastery & Leitner spaced repetition schedule."""
    __tablename__ = "skill_mastery"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    skill_key = Column(String(120), nullable=False, index=True)
    skill_name = Column(String(120), nullable=False)
    mastery_prob = Column(Float, default=0.35)
    leitner_box = Column(Integer, default=0)               # 0..5 -> REVIEW_DAYS
    attempts_count = Column(Integer, default=0)
    mastered_count = Column(Integer, default=0)
    next_review_at = Column(DateTime, nullable=True)
    last_practiced_at = Column(DateTime, nullable=True)


class LearnerProfile(Base):
    """Student self-declared learning profile (6D Learner Model input)."""
    __tablename__ = "learner_profiles"

    student_id = Column(String(64), primary_key=True)
    goal = Column(String(64), nullable=True)
    pace = Column(String(32), nullable=True)               # slow | normal | fast
    when_stuck = Column(String(64), nullable=True)
    daily_min = Column(Integer, nullable=True)
    motivation = Column(Integer, nullable=True)            # 1..5
    note = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=utcnow)


class AdaptiveAssignment(Base):
    """Instructor-assigned adaptive intervention/drill for a student."""
    __tablename__ = "adaptive_assignments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    teacher_id = Column(String(64), nullable=False)
    task_id = Column(String(64), nullable=True)
    action_type = Column(String(32), nullable=False)       # edge_case_drill | code_tracing_drill | algorithm_practice | scaffolding_support
    reason = Column(Text, nullable=False)
    status = Column(String(16), default="pending")         # pending | completed
    created_at = Column(DateTime, default=utcnow)
    completed_at = Column(DateTime, nullable=True)


# Research tables: study_courses, study_enrollments, consent_records, event_logs, llm_interaction_logs, audit_logs
RM = build_research_models(Base)


def _add_missing_columns():
    """Lightweight additive migration for existing SQLite databases (no data loss)."""
    if not DATABASE_URL.startswith("sqlite"):
        return
    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in existing or col.primary_key:
                    continue
                coltype = col.type.compile(dialect=engine.dialect)
                default = ""
                if col.default is not None and getattr(col.default, "is_scalar", False):
                    val = col.default.arg
                    if isinstance(val, bool):
                        default = f" DEFAULT {int(val)}"
                    elif isinstance(val, (int, float)):
                        default = f" DEFAULT {val}"
                    elif isinstance(val, str):
                        default = " DEFAULT '" + val.replace("'", "''") + "'"
                conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {coltype}{default}'))


def init_db():
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()
