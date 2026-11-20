# -*- coding: utf-8 -*-
"""
DATABASE & ORM MODELS
Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử (prog_eval_agent)
NCS Nguyễn Trọng Nhân - Luận án Tiến sĩ Sư phạm Tin học
"""

import os
import json
import uuid
import hashlib
from datetime import datetime
from typing import Optional, List, Dict, Any

from sqlalchemy import (
    create_engine, Column, String, Integer, Float, Text, Boolean, DateTime, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DB_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "prog_eval_production.db")
DATABASE_URL = f"sqlite:///{DB_FILE}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return hash_password(plain_password) == hashed_password


class User(Base):
    __tablename__ = "users"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String(64), unique=True, nullable=False, index=True)
    full_name = Column(String(128), nullable=False)
    role = Column(String(32), default="student")  # 'student' or 'instructor'
    password_hash = Column(String(128), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class ProgrammingTask(Base):
    __tablename__ = "programming_tasks"

    id = Column(String(64), primary_key=True)  # e.g. "TASK_ALGO_BINARY_SEARCH_ROTATED"
    title = Column(String(256), nullable=False)
    slug = Column(String(128), unique=True, nullable=False)
    category = Column(String(64), default="Algorithm")
    difficulty = Column(String(32), default="Medium")
    function_name = Column(String(64), nullable=False)
    description = Column(Text, nullable=False)
    input_format = Column(Text, nullable=False)
    output_format = Column(Text, nullable=False)
    constraints = Column(Text, nullable=False)
    boilerplate_code = Column(Text, nullable=False)
    reference_solution = Column(Text, nullable=True)
    standard_test_cases = Column(Text, default="[]")  # JSON list of test cases
    edge_case_hints = Column(Text, default="[]")      # JSON list of hints
    created_at = Column(DateTime, default=datetime.utcnow)


class TestCaseModel(Base):
    __tablename__ = "test_cases"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String(64), ForeignKey("programming_tasks.id"), nullable=False, index=True)
    test_type = Column(String(32), default="standard_sample")  # standard_sample, standard_hidden, custom_edge
    input_args = Column(Text, nullable=False)                  # JSON list or dict
    expected_output = Column(Text, nullable=False)              # JSON value
    is_edge_case = Column(Boolean, default=False)
    edge_description = Column(String(256), nullable=True)
    created_by = Column(String(64), default="system")
    created_at = Column(DateTime, default=datetime.utcnow)


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(String(64), primary_key=True, default=lambda: f"sub_{int(datetime.utcnow().timestamp())}_{uuid.uuid4().hex[:6]}")
    student_id = Column(String(64), nullable=False, index=True)
    student_name = Column(String(128), nullable=False)
    task_id = Column(String(64), ForeignKey("programming_tasks.id"), nullable=False, index=True)
    task_title = Column(String(256), nullable=False)
    code_snippet = Column(Text, nullable=False)
    language = Column(String(32), default="python")
    status = Column(String(32), default="submitted")  # passed, failed, edge_case_required, compile_error

    execution_time_ms = Column(Float, default=0.0)
    memory_kb = Column(Float, default=0.0)

    # Standard test metrics
    standard_tests_passed = Column(Integer, default=0)
    standard_tests_total = Column(Integer, default=0)
    test_cases_passed_ratio = Column(Float, default=0.0)

    # Custom Edge test metrics
    custom_edge_tests_created = Column(Integer, default=0)
    custom_edge_cases = Column(Text, default="[]")  # JSON
    edge_tests_passed = Column(Integer, default=0)
    edge_tests_total = Column(Integer, default=0)
    edge_tests_passed_ratio = Column(Float, default=0.0)

    # Pedagogical Rule Guard status
    is_edge_rule_triggered = Column(Boolean, default=False)
    rule_alerts = Column(Text, default="[]")  # JSON list of triggered rules

    # Rubric assessment
    rubric_scores = Column(Text, default="{}")  # JSON: {D1: 3.0, D2: 2.5, ...}
    overall_competency_tier = Column(String(32), default="DEVELOPING")

    # Telemetry & AI Dependency & Affect Detection
    student_self_edit_ratio = Column(Float, default=1.0)
    ai_similarity = Column(Float, default=0.0)
    code_tracing_passed = Column(Boolean, default=False)
    code_tracing_challenge_id = Column(String(64), nullable=True)
    affective_state = Column(String(64), default="ENGAGED_FLOW")
    debug_duration_sec = Column(Float, default=0.0)

    created_at = Column(DateTime, default=datetime.utcnow)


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
    created_at = Column(DateTime, default=datetime.utcnow)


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
    created_at = Column(DateTime, default=datetime.utcnow)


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
    created_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    Base.metadata.create_all(bind=engine)
    # Safe SQLite column migration for Submission table
    try:
        from sqlalchemy import text
        with engine.connect() as conn:
            existing_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(submissions)")).fetchall()]
            new_cols = {
                "code_tracing_passed": "BOOLEAN DEFAULT 0",
                "code_tracing_challenge_id": "VARCHAR(64)",
                "affective_state": "VARCHAR(64) DEFAULT 'ENGAGED_FLOW'",
                "debug_duration_sec": "FLOAT DEFAULT 0.0"
            }
            for col_name, col_def in new_cols.items():
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE submissions ADD COLUMN {col_name} {col_def}"))
            conn.commit()
    except Exception as e:
        pass
