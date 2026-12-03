# -*- coding: utf-8 -*-
"""
HỆ THỐNG ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH VỚI AI TÁC TỬ
Standalone Web Application & Sandbox Chấm Test Case / Edge Case Tự động
Tenant: prog_eval_agent | NCS Nguyễn Trọng Nhân
Đại học Sư phạm - Đại học Đà Nẵng

Phase 1 (production readiness): đăng nhập/phân quyền, nhóm thực nghiệm TN/ĐC, đồng thuận nghiên cứu,
telemetry tính ở máy chủ, test ẩn, thử thách Code Tracing lưu ở máy chủ, trợ giảng AI qua llm_gateway
có bộ lọc chống giải hộ, HITL rubric review + kappa, xuất dữ liệu ẩn danh, PDF Unicode.
"""

import csv
import datetime
import io
import json
import logging
import os
import secrets
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, Any, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from packages.common import config, llm_gateway, security
from packages.common import research_export as rx
from packages.common.research_models import (GROUP_CONTROL, adaptation_enabled, audit, consenting_user_ids,
                                             enrollment_of, log_event, log_llm)
from packages.common.research_router import build_research_router
from packages.common.static_ui import COMMON_JS, login_page

from packages.eval_engine.database import (
    RM, SessionLocal, init_db, User, ProgrammingTask, Submission, RuleAlertLog, CodeTracingLog,
    CodeTracingChallenge, AffectiveLog, RunLog, RubricReview, LearnerCheckin, CareNote, SurveyResponse
)
from packages.eval_engine.student_care import (
    CHECKIN_MOODS, CHECKIN_DIFFICULTIES, CARE_KINDS, compute_student_care_board
)
from packages.eval_engine.behavior_metrics import behavior_profile
from packages.eval_engine.survey_3wave import (
    ALL_CONSTRUCT_CODES, SV_WAVES, get_survey_response, save_survey_response
)
from packages.eval_engine.skill_mastery import skills_progress, update_skill_mastery
from packages.eval_engine.learner_profile import (
    assign_adaptive_task, build_learner_model_6d, get_learner_profile,
    refresh_adaptive_assignments, save_learner_profile,
)
from packages.eval_engine.class_report import class_report_data
from packages.eval_engine.code_sandbox import ProgrammingCodeSandbox
from packages.eval_engine.edge_case_analyzer import EdgeCaseAnalyzer
from packages.eval_engine.pedagogical_guard import PedagogicalRuleGuard
from packages.eval_engine.rubric_evaluator import RubricEvaluator
from packages.eval_engine.db_seeder import seed_database
from packages.eval_engine.ai_dependency_detector import AIDependencyDetector
from packages.eval_engine.code_tracing_engine import CodeTracingEngine
from packages.eval_engine.report_generator import ReportUnavailable, generate_student_competency_pdf
from packages.eval_engine import ai_assistant, telemetry
from packages.eval_engine.agreement import agreement_report

log = logging.getLogger("prog_eval")
PROJECT_ROOT = Path(__file__).resolve().parent
PROMPTS = llm_gateway.PromptLibrary(ai_assistant.PROMPTS_PATH)
DOMAINS = ["D1", "D2", "D3", "D4", "D5", "D6"]
MAX_CODE_CHARS = 20000
MAX_EDGE_TESTS = 30
NEUTRAL_ASSISTANT_MESSAGE = ("Trợ lý AI không được kích hoạt trong phiên học này. "
                             "Bạn hãy tiếp tục tự giải bài và sử dụng các gợi ý trong đề bài.")


@asynccontextmanager
async def lifespan(_app):
    init_db()
    seed_database()
    yield


app = FastAPI(
    title="Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử (prog_eval_agent)",
    description="Web IDE & Sandbox tự động kiểm tra Test Case, Edge Cases, Chống Lệ thuộc AI & Code Tracing cho SV Sư phạm Tin học",
    version="1.2.0",
    lifespan=lifespan,
)
if config.cors_origins():
    app.add_middleware(CORSMiddleware, allow_origins=config.cors_origins(), allow_credentials=True,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Authorization"])

sandbox = ProgrammingCodeSandbox(timeout_seconds=3.0)


# ------------------------------------------------------------------------------
# DB / Auth wiring
# ------------------------------------------------------------------------------

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _load_user(user_id: str) -> Optional[Dict[str, Any]]:
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.id == str(user_id)).first()
        if not u:
            return None
        return {"id": u.id, "role": u.role, "name": u.full_name, "username": u.username,
                "is_active": u.is_active is not False}
    finally:
        db.close()


optional_user, current_user, require_roles = security.make_auth(_load_user, PROJECT_ROOT)
staff_user = require_roles("instructor", "admin")
admin_user = require_roles("admin")
login_limiter = security.LoginRateLimiter()

app.include_router(build_research_router(get_db, RM, current_user, require_roles,
                                         allowed_event_types=telemetry.CLIENT_EVENT_TYPES))


def _home_for(role: str) -> str:
    return "/teacher" if security._normalize_role(role) in security.STAFF_ROLES else "/"


# ------------------------------------------------------------------------------
# Pydantic Schemas
# ------------------------------------------------------------------------------

class EdgeTestCaseItem(BaseModel):
    input_args: Any
    expected_output: Any
    edge_description: Optional[str] = Field("", max_length=300)


class SandboxRunRequest(BaseModel):
    task_id: str = Field(..., max_length=64)
    code_snippet: str = Field(..., max_length=MAX_CODE_CHARS)
    custom_edge_tests: Optional[List[EdgeTestCaseItem]] = Field(default_factory=list, max_length=MAX_EDGE_TESTS)


class TelemetryAnalyzeRequest(BaseModel):
    """Only the task and the current code are accepted; all metrics are computed server-side."""
    task_id: str = Field(..., max_length=64)
    current_code: Optional[str] = Field("", max_length=MAX_CODE_CHARS)


class CodeTracingVerifyRequest(BaseModel):
    task_id: str = Field(..., max_length=64)
    challenge_id: str = Field(..., max_length=64)
    answers: Dict[str, Any]


class AIAssistantPromptRequest(BaseModel):
    task_id: str = Field(..., max_length=64)
    prompt_text: str = Field(..., min_length=1, max_length=2000)
    request_type: Optional[str] = Field("ask_hint", max_length=32)  # 'ask_hint', 'request_code', 'explain_error'
    current_code: Optional[str] = Field("", max_length=MAX_CODE_CHARS)


class SubmissionRequest(BaseModel):
    """Client-trusted telemetry fields of v1.1 (student_id, student_name, student_self_edit_ratio,
    ai_similarity, code_tracing_passed, debug_duration_sec, affective_state, keystrokes, pasted_chars,
    pasted_snippets ...) are no longer part of the schema and are ignored if sent."""
    task_id: str = Field(..., max_length=64)
    code_snippet: str = Field(..., max_length=MAX_CODE_CHARS)
    custom_edge_tests: Optional[List[EdgeTestCaseItem]] = Field(default_factory=list, max_length=MAX_EDGE_TESTS)
    student_request_type: Optional[str] = Field("tu_lam_bai", max_length=32)


class LoginIn(BaseModel):
    username: str = Field(..., max_length=64)
    password: str = Field(..., max_length=256)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(..., max_length=256)
    new_password: str = Field(..., max_length=256)


class StudentIn(BaseModel):
    username: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_.\-@]+$")
    full_name: str = Field(..., min_length=1, max_length=128)
    role: Optional[str] = "student"


class StudentImportIn(BaseModel):
    csv_text: str = Field(..., max_length=500_000)


class ReviewIn(BaseModel):
    rater_role: str = Field("primary", pattern="^(primary|secondary)$")
    decision: str = Field(..., pattern="^(accept|adjust|reject)$")
    scores: Optional[Dict[str, Optional[float]]] = None
    reason: Optional[str] = Field("", max_length=4000)


# ------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------

def _task_or_404(db, task_id: str) -> ProgrammingTask:
    task = db.query(ProgrammingTask).filter(ProgrammingTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


def _all_tests(task) -> List[Dict[str, Any]]:
    try:
        return json.loads(task.standard_test_cases or "[]")
    except ValueError:
        return []


def _public_tests(task) -> List[Dict[str, Any]]:
    return [{k: v for k, v in t.items() if k != "hidden"} for t in _all_tests(task) if not t.get("hidden")]


def _edge_dicts(items) -> List[Dict[str, Any]]:
    return [t.model_dump() for t in (items or [])][:MAX_EDGE_TESTS]


def _loads(s, default):
    try:
        v = json.loads(s) if s else default
        return v if v is not None else default
    except (ValueError, TypeError):
        return default


def _edge_analysis(edges: List[Dict[str, Any]], exec_res: Dict[str, Any]) -> Dict[str, Any]:
    a = EdgeCaseAnalyzer.analyze_submission_edge_cases(edges)
    valid = int(exec_res.get("custom_edge_tests_created", 0))
    min_edges = PedagogicalRuleGuard.min_edge_tests()
    a["custom_edge_tests_submitted"] = a["custom_edge_tests_created"]
    a["custom_edge_tests_created"] = valid
    a["has_sufficient_edges"] = valid >= min_edges
    for vt, er in zip(a["validated_tests"], exec_res.get("edge_results", [])):
        for k in ("input_valid", "expected_verified", "duplicate", "same_as_public_test", "counted"):
            vt[k] = er.get(k)
        vt["is_genuine_edge"] = bool(vt.get("is_genuine_edge")) and bool(er.get("counted"))
    a["feedback"] = (f"Đã có {valid} test biên hợp lệ (phân biệt, khác test mẫu, kết quả mong đợi đúng)."
                     if valid >= min_edges else
                     f"Mới có {valid}/{min_edges} test biên hợp lệ. Cần bổ sung thêm.")
    return a


def _run_summary(exec_res: Dict[str, Any]) -> Dict[str, Any]:
    failed = [{"input_args": r["input_args"], "expected_output": r["expected_output"], "actual_output": r["actual_output"]}
              for r in exec_res.get("standard_results", []) if not r.get("hidden") and not r.get("passed")]
    return {"status": "OK" if exec_res.get("success") else exec_res.get("error_type"),
            "message": exec_res.get("message"), "pass_ratio": exec_res.get("test_cases_passed_ratio", 0.0),
            "failed_public_tests": failed[:3]}


def _last_run_summary(db, user_id: str, task_id: str) -> Optional[Dict[str, Any]]:
    r = (db.query(RunLog).filter(RunLog.student_id == str(user_id), RunLog.task_id == task_id)
         .order_by(RunLog.created_at.desc(), RunLog.id.desc()).first())
    return _loads(r.summary_json, None) if r else None


def _create_challenge(db, user_id: str, task: ProgrammingTask, code: Optional[str] = None,
                      submission_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if code is None:
        latest = (db.query(Submission).filter(Submission.student_id == str(user_id), Submission.task_id == task.id)
                  .order_by(Submission.created_at.desc()).first())
        if latest:
            code, submission_id = latest.code_snippet, latest.id
    public_inputs = [t.get("input_args") for t in _public_tests(task)]
    spec = CodeTracingEngine.build_challenge(task.id, task.function_name, code, public_inputs)
    if not spec:
        return None
    rec = CodeTracingChallenge(student_id=str(user_id), task_id=task.id, submission_id=submission_id,
                               template_id=spec["template_id"], questions_json=json.dumps(spec, ensure_ascii=False))
    db.add(rec)
    db.flush()
    log_event(db, RM, user_id, "tracing_challenge_issued", task.id,
              {"challenge_id": rec.id, "template_id": spec["template_id"], "submission_id": submission_id}, commit=False)
    return CodeTracingEngine.public_view(rec.id, task.id, spec)


def _affect(tel: Dict[str, Any], stuck: int) -> Dict[str, Any]:
    return AIDependencyDetector.detect_affective_state(
        debug_duration_sec=float(tel.get("time_on_task_s") or 0.0),
        idle_hesitation_sec=float(tel.get("idle_since_last_event_s") or 0.0),
        consecutive_errors=stuck)


def _log_affect(db, user_id: str, task_id: str, affect: Dict[str, Any]) -> None:
    """Persist affect episodes, at most one per state every 5 minutes (telemetry polls every few seconds)."""
    if not affect.get("should_intervene"):
        return
    since = config.utcnow() - datetime.timedelta(minutes=5)
    recent = (db.query(AffectiveLog).filter(AffectiveLog.student_id == str(user_id), AffectiveLog.task_id == task_id,
                                            AffectiveLog.affective_state == affect["affective_state"],
                                            AffectiveLog.created_at >= since).first())
    if recent:
        return
    db.add(AffectiveLog(student_id=str(user_id), task_id=task_id, affective_state=affect["affective_state"],
                        debug_duration_sec=affect["debug_duration_sec"], idle_hesitation_sec=affect["idle_hesitation_sec"],
                        consecutive_errors=affect["consecutive_errors"],
                        scaffolding_message=affect["pedagogical_empathy_scaffold"]))


def _flags_of(sub: Submission) -> List[str]:
    return sorted({a.get("rule_id") for a in _loads(sub.rule_alerts, []) if isinstance(a, dict) and a.get("rule_id")})


def _latest_reviews(db, submission_ids: List[str]) -> Dict[str, Dict[str, RubricReview]]:
    out: Dict[str, Dict[str, RubricReview]] = {}
    if not submission_ids:
        return out
    rows = (db.query(RubricReview).filter(RubricReview.submission_id.in_(submission_ids))
            .order_by(RubricReview.created_at, RubricReview.id).all())
    for r in rows:
        out.setdefault(r.submission_id, {})[r.rater_role] = r
    return out


def _review_dict(r: Optional[RubricReview], db=None) -> Optional[Dict[str, Any]]:
    if r is None:
        return None
    name = None
    if db is not None:
        u = db.query(User).filter(User.id == r.rater_id).first()
        name = u.full_name if u else None
    return {"id": r.id, "submission_id": r.submission_id, "rater_id": r.rater_id, "rater_name": name,
            "rater_role": r.rater_role, "scores": r.scores(), "decision": r.decision, "reason": r.reason,
            "created_at": r.created_at}


def _course_lookup(db) -> Dict[int, str]:
    return {c.id: c.code for c in db.query(RM.StudyCourse).all()}


def _sub_experiment(db, sub: Submission, cache: Dict[str, Any]) -> Dict[str, Any]:
    if sub.study_group:
        return {"course_id": sub.course_id, "study_group": sub.study_group, "experiment_round": sub.experiment_round}
    if sub.student_id not in cache:
        e = enrollment_of(db, RM, sub.student_id)
        cache[sub.student_id] = ({"course_id": e.course_id, "study_group": e.study_group,
                                  "experiment_round": e.experiment_round} if e else
                                 {"course_id": None, "study_group": None, "experiment_round": None})
    return cache[sub.student_id]


def _iso(v):
    return v.isoformat() if isinstance(v, datetime.datetime) else v


# ------------------------------------------------------------------------------
# Auth & account management
# ------------------------------------------------------------------------------

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "system": "prog_eval_agent", "tenant": "prog_eval_agent",
            "timestamp": config.utcnow().isoformat()}


@app.get("/login", response_class=HTMLResponse)
def get_login_page():
    return HTMLResponse(login_page("Đánh giá Năng lực Lập trình với AI Tác tử",
                                   "Đăng nhập bằng tài khoản do giảng viên cấp"))


@app.post("/api/auth/login")
def auth_login(body: LoginIn, request: Request, response: Response, db=Depends(get_db)):
    username = body.username.strip()
    key = f"{username.lower()}|{request.client.host if request.client else ''}"
    if login_limiter.blocked(key):
        raise HTTPException(429, "Đăng nhập sai quá nhiều lần. Vui lòng thử lại sau ít phút.")
    u = db.query(User).filter(User.username == username).first()
    if not u or u.is_active is False or not security.verify_password(body.password, u.password_hash):
        login_limiter.fail(key)
        raise HTTPException(401, "Tên đăng nhập hoặc mật khẩu không đúng.")
    login_limiter.reset(key)
    if security.needs_rehash(u.password_hash):
        u.password_hash = security.hash_password(body.password)
    audit(db, RM, u.id, "LOGIN", "user", u.id, commit=False)
    db.commit()
    token = security.create_token(u.id, u.role, project_root=PROJECT_ROOT)
    security.set_auth_cookie(response, token)
    return {"success": True, "token": token, "home": _home_for(u.role), "must_change_password": bool(u.must_change_password),
            "user": {"id": u.id, "username": u.username, "full_name": u.full_name,
                     "role": security._normalize_role(u.role)}}


@app.post("/api/auth/logout")
def auth_logout(response: Response):
    security.clear_auth_cookie(response)
    return {"success": True}


@app.get("/api/auth/me")
def auth_me(user=Depends(current_user), db=Depends(get_db)):
    u = db.query(User).filter(User.id == user.id).first()
    return {"id": user.id, "username": u.username if u else user.id, "full_name": u.full_name if u else user.get("name"),
            "role": user.role, "is_staff": user.is_staff, "must_change_password": bool(u and u.must_change_password)}


@app.post("/api/auth/change-password")
def auth_change_password(body: ChangePasswordIn, user=Depends(current_user), db=Depends(get_db)):
    u = db.query(User).filter(User.id == user.id).first()
    if not u or not security.verify_password(body.current_password, u.password_hash):
        raise HTTPException(400, "Mật khẩu hiện tại không đúng.")
    err = security.validate_new_password(body.new_password)
    if err:
        raise HTTPException(422, err)
    u.password_hash = security.hash_password(body.new_password)
    u.must_change_password = False
    audit(db, RM, user.id, "PASSWORD_CHANGED", "user", user.id, commit=False)
    db.commit()
    return {"success": True}


def _create_account(db, actor, username: str, full_name: str, role: str = "student") -> Dict[str, Any]:
    role = security._normalize_role(role)
    if role != "student" and actor.role != "admin":
        raise HTTPException(403, "Chỉ quản trị viên được tạo tài khoản giảng viên/quản trị.")
    if db.query(User).filter(User.username == username).first():
        return {"username": username, "created": False, "temp_password": None}
    temp = secrets.token_urlsafe(9)
    db.add(User(id=username, username=username, full_name=full_name, role=role,
                password_hash=security.hash_password(temp), must_change_password=True))
    audit(db, RM, actor.id, "USER_CREATE", "user", username, after={"role": role}, commit=False)
    return {"username": username, "created": True, "temp_password": temp, "role": role}


@app.post("/api/admin/students")
def admin_create_student(body: StudentIn, user=Depends(staff_user), db=Depends(get_db)):
    res = _create_account(db, user, body.username.strip(), body.full_name.strip(), body.role or "student")
    db.commit()
    if not res["created"]:
        raise HTTPException(409, "Tên đăng nhập đã tồn tại.")
    return res


@app.post("/api/admin/students/import")
def admin_import_students(body: StudentImportIn, user=Depends(staff_user), db=Depends(get_db)):
    """CSV with header or rows: username,full_name (one student per line). Temp passwords are returned once."""
    out, errors = [], []
    reader = csv.reader(io.StringIO(body.csv_text.lstrip("\ufeff")))
    for n, row in enumerate(reader, 1):
        if not row or not row[0].strip():
            continue
        uname = row[0].strip()
        name = (row[1].strip() if len(row) > 1 else "") or uname
        if n == 1 and uname.lower() in {"username", "ma_sv", "student_id", "mssv"}:
            continue
        try:
            StudentIn(username=uname, full_name=name)
        except Exception:
            errors.append({"line": n, "username": uname[:64], "error": "Tên đăng nhập không hợp lệ"})
            continue
        out.append(_create_account(db, user, uname, name[:128], "student"))
    db.commit()
    return {"success": True, "accounts": out, "errors": errors,
            "created": sum(1 for a in out if a["created"])}


@app.get("/api/admin/students")
def admin_list_students(user=Depends(staff_user), db=Depends(get_db)):
    rows = db.query(User).order_by(User.created_at).all()
    return [{"id": u.id, "username": u.username, "full_name": u.full_name, "role": security._normalize_role(u.role),
             "is_active": u.is_active is not False, "must_change_password": bool(u.must_change_password)} for u in rows]


# ------------------------------------------------------------------------------
# Tasks & sandbox
# ------------------------------------------------------------------------------

def _task_public(t: ProgrammingTask, full: bool) -> Dict[str, Any]:
    all_tests = _all_tests(t)
    pub = _public_tests(t)
    d = {
        "id": t.id, "title": t.title, "slug": t.slug, "category": t.category, "difficulty": t.difficulty,
        "function_name": t.function_name, "description": t.description, "input_format": t.input_format,
        "output_format": t.output_format, "constraints": t.constraints, "boilerplate_code": t.boilerplate_code,
        "standard_tests_count": len(all_tests), "public_tests_count": len(pub),
        "hidden_tests_count": len(all_tests) - len(pub), "edge_case_hints": _loads(t.edge_case_hints, []),
        "min_custom_edge_tests": PedagogicalRuleGuard.min_edge_tests(),
    }
    if full:
        d["standard_tests"] = pub
    else:
        d["sample_tests"] = pub[:2]
    return d


@app.get("/api/tasks")
def list_tasks(user=Depends(current_user), db=Depends(get_db)):
    return [_task_public(t, full=False) for t in db.query(ProgrammingTask).order_by(ProgrammingTask.id).all()]


@app.get("/api/tasks/{task_id}")
def get_task_detail(task_id: str, user=Depends(current_user), db=Depends(get_db)):
    """Only PUBLIC test cases are returned; hidden tests and the reference solution stay on the server."""
    return _task_public(_task_or_404(db, task_id), full=True)


@app.post("/api/sandbox/run-tests")
def run_sandbox_tests(req: SandboxRunRequest, user=Depends(current_user), db=Depends(get_db)):
    """Chạy thử mã với bộ test chuẩn (công khai + ẩn) và test biên; ghi RunLog + sự kiện run_tests."""
    task = _task_or_404(db, req.task_id)
    edges = _edge_dicts(req.custom_edge_tests)
    exec_res = sandbox.execute_and_test(req.code_snippet, _all_tests(task), edges, task.function_name,
                                        reference_solution=task.reference_solution)
    exec_res["edge_analysis"] = _edge_analysis(edges, exec_res)
    run = RunLog(student_id=str(user.id), task_id=task.id, code_snapshot=req.code_snippet[:MAX_CODE_CHARS],
                 status="OK" if exec_res.get("success") else exec_res.get("error_type"),
                 tests_passed=exec_res.get("standard_tests_passed", 0), tests_total=exec_res.get("standard_tests_total", 0),
                 pass_ratio=exec_res.get("test_cases_passed_ratio", 0.0) if exec_res.get("success") else 0.0,
                 edge_tests_valid=exec_res.get("custom_edge_tests_created", 0),
                 summary_json=json.dumps(_run_summary(exec_res), ensure_ascii=False)[:8000])
    db.add(run)
    db.flush()
    log_event(db, RM, user.id, "run_tests", task.id,
              {"run_log_id": run.id, "pass_ratio": run.pass_ratio, "status": run.status,
               "tests_passed": run.tests_passed, "tests_total": run.tests_total,
               "edge_tests_valid": run.edge_tests_valid, "code_chars": len(req.code_snippet)}, commit=False)
    db.commit()
    exec_res["run_log_id"] = run.id
    return exec_res


@app.post("/api/telemetry/analyze")
def analyze_telemetry(req: TelemetryAnalyzeRequest, user=Depends(current_user), db=Depends(get_db)):
    """Server-side telemetry for the current user+task, computed from the raw EventLog."""
    task = _task_or_404(db, req.task_id)
    tel = telemetry.compute_task_telemetry(db, user.id, task.id, req.current_code or "")
    stuck = telemetry.stuck_attempts(db, user.id, task.id)
    affect = _affect(tel, stuck)
    adaptive = adaptation_enabled(db, RM, user.id)
    ratio = tel["student_self_edit_ratio"]
    warn = PedagogicalRuleGuard.is_ai_dependency(tel["ai_prompt_copy_paste_similarity"], 0.0 if ratio is None else ratio)
    _log_affect(db, user.id, task.id, affect)
    db.commit()
    intervene = bool(affect["should_intervene"]) and adaptive
    return {
        "task_id": task.id, "adaptation_enabled": adaptive,
        "student_self_edit_ratio": ratio,
        "ai_prompt_copy_paste_similarity": tel["ai_prompt_copy_paste_similarity"],
        "is_ai_dependency_warning": warn,
        "affective_state": affect["affective_state"],
        "affect_details": {**affect, "should_intervene": intervene},
        "pedagogical_empathy_scaffold": affect["pedagogical_empathy_scaffold"] if intervene else "",
        "should_trigger_code_tracing": warn and adaptive,
        "student_stuck_attempts": stuck,
        "telemetry": tel,
    }


# ------------------------------------------------------------------------------
# Code tracing
# ------------------------------------------------------------------------------

@app.get("/api/code-tracing/challenge")
def get_code_tracing_challenge(task_id: str = Query(..., max_length=64), user=Depends(current_user), db=Depends(get_db)):
    """Tạo một bản thể thử thách (câu hỏi truy vết theo bài + câu dự đoán đầu ra từ mã đã nộp)."""
    task = _task_or_404(db, task_id)
    ch = _create_challenge(db, user.id, task)
    if ch is None:
        raise HTTPException(404, "Chưa có thử thách Code Tracing cho bài này (hãy nộp bài trước).")
    db.commit()
    return ch


@app.post("/api/code-tracing/verify")
def verify_code_tracing(req: CodeTracingVerifyRequest, user=Depends(current_user), db=Depends(get_db)):
    """Thẩm định câu trả lời ở máy chủ. challenge_id không tồn tại / không thuộc người dùng -> 404."""
    rec = (db.query(CodeTracingChallenge)
           .filter(CodeTracingChallenge.id == req.challenge_id, CodeTracingChallenge.student_id == str(user.id)).first())
    if rec is None or rec.task_id != req.task_id:
        raise HTTPException(404, "Không tìm thấy thử thách Code Tracing.")
    if rec.answered:
        raise HTTPException(409, "Thử thách này đã được trả lời. Hãy yêu cầu một thử thách mới.")
    spec = _loads(rec.questions_json, {"questions": []})
    answers = {str(k)[:64]: str(v)[:500] for k, v in (req.answers or {}).items()}
    pass_pct = float(PedagogicalRuleGuard.param("RULE_AI_DEPENDENCY_WARNING", "tracing_pass_percent", 75))
    result = CodeTracingEngine.verify_answers(spec, answers, pass_pct)
    rec.answered = True
    log_entry = CodeTracingLog(student_id=str(user.id), task_id=rec.task_id, challenge_id=rec.id,
                               submission_id=rec.submission_id, passed=result["passed"],
                               score_percent=result["score_percent"],
                               answers_json=json.dumps(answers, ensure_ascii=False),
                               feedback_json=json.dumps(result.get("feedback_items", []), ensure_ascii=False))
    db.add(log_entry)
    db.flush()
    log_event(db, RM, user.id, "tracing_answer", rec.task_id,
              {"challenge_id": rec.id, "passed": result["passed"], "score_percent": result["score_percent"]}, commit=False)
    db.commit()
    result["challenge_id"] = rec.id
    result["log_id"] = log_entry.id
    return result


# ------------------------------------------------------------------------------
# AI assistant (scaffolding agent)
# ------------------------------------------------------------------------------

@app.post("/api/ai-assistant/prompt")
def ai_assistant_prompt(req: AIAssistantPromptRequest, user=Depends(current_user), db=Depends(get_db)):
    """
    Trợ giảng AI Socratic qua llm_gateway (system prompt của tenant: pedagogical_guard + scaffolding_agent),
    bộ lọc đầu ra RULE_NO_DIRECT_CODE_SOLUTION, bậc giàn giáo theo số lần thất bại liên tiếp.
    Nhóm ĐỐI CHỨNG (CONTROL): trợ lý tắt, chỉ ghi sự kiện.
    """
    task = _task_or_404(db, req.task_id)
    if not adaptation_enabled(db, RM, user.id):
        log_event(db, RM, user.id, "hint_request", task.id, {"disabled": True, "study_group": GROUP_CONTROL,
                                                             "prompt_chars": len(req.prompt_text)})
        return {"enabled": False, "message": NEUTRAL_ASSISTANT_MESSAGE, "blocked_full_code": False}

    stuck = telemetry.stuck_attempts(db, user.id, task.id)
    tier = PedagogicalRuleGuard.scaffolding_tier_for(stuck)
    code_req = ai_assistant.is_code_request(req.prompt_text, req.request_type)
    last_run = _last_run_summary(db, user.id, task.id)
    fallback = ai_assistant.template_reply(task, tier, code_req, last_run)
    sys_prompt = ai_assistant.system_prompt(PROMPTS, tier)
    umsg = ai_assistant.user_message(task, req.current_code or "", req.prompt_text, last_run)
    result = llm_gateway.chat([{"role": "system", "content": sys_prompt}, {"role": "user", "content": umsg}],
                              fallback=fallback, output_filter=ai_assistant.no_code_output_filter(task.function_name))
    rec = log_llm(db, RM, user.id, "scaffolding_agent", result, user_message=umsg, system_prompt=sys_prompt,
                  object_id=task.id, commit=False)
    db.flush()
    log_event(db, RM, user.id, "hint_request", task.id,
              {"tier": tier, "stuck_attempts": stuck, "code_request": code_req, "blocked": result.blocked,
               "fallback": result.fallback, "llm_log_id": rec.id}, commit=False)
    blocked = code_req or result.blocked
    if blocked:
        r = PedagogicalRuleGuard.rule("RULE_NO_DIRECT_CODE_SOLUTION")
        db.add(RuleAlertLog(student_id=str(user.id), task_id=task.id, rule_id=r["rule_id"], severity=r["severity"],
                            intervention=r["intervention"],
                            message=(result.block_reason or "Sinh viên yêu cầu mã giải sẵn; trợ lý chuyển sang gợi ý Socratic.")))
    db.commit()
    return {"enabled": True, "message": result.text, "scaffolding_tier": tier, "student_stuck_attempts": stuck,
            "blocked_full_code": blocked, "rule_intervention": "RULE_NO_DIRECT_CODE_SOLUTION" if blocked else None,
            "source": "template" if result.fallback else "llm", "llm_log_id": rec.id}


# ------------------------------------------------------------------------------
# Submission
# ------------------------------------------------------------------------------

@app.post("/api/sandbox/submit")
def submit_and_evaluate(req: SubmissionRequest, user=Depends(current_user), db=Depends(get_db)):
    """
    Nộp bài chính thức: chạy toàn bộ test (kể cả test ẩn), thẩm định test biên bằng lời giải mẫu trong sandbox,
    tính telemetry ở máy chủ, rà soát quy tắc sư phạm, chấm rubric heuristic và lưu CSDL.
    """
    task = _task_or_404(db, req.task_id)
    u = db.query(User).filter(User.id == user.id).first()
    edges = _edge_dicts(req.custom_edge_tests)

    exec_res = sandbox.execute_and_test(req.code_snippet, _all_tests(task), edges, task.function_name,
                                        reference_solution=task.reference_solution)
    edge_analysis = _edge_analysis(edges, exec_res)
    edge_count = int(exec_res.get("custom_edge_tests_created", 0))
    success = bool(exec_res.get("success"))
    std_pass_ratio = float(exec_res.get("test_cases_passed_ratio", 0.0)) if success else 0.0
    edge_pass_ratio = float(exec_res.get("edge_tests_passed_ratio", 0.0))

    tel = telemetry.compute_task_telemetry(db, user.id, task.id, req.code_snippet)
    self_edit = tel["student_self_edit_ratio"]
    self_edit_for_rules = 0.0 if self_edit is None else self_edit  # no typing evidence => not self-typed
    ai_sim = tel["ai_prompt_copy_paste_similarity"]
    failed_now = (not success) or std_pass_ratio < 1.0
    stuck = telemetry.stuck_attempts(db, user.id, task.id) + 1 if failed_now else 0
    tier = telemetry.last_hint_tier(db, user.id, task.id)
    tracing = telemetry.code_tracing_passed(db, user.id, task.id)
    adaptive = adaptation_enabled(db, RM, user.id)
    affect = _affect(tel, stuck)

    guard_context = {
        "test_cases_passed_ratio": std_pass_ratio,
        "custom_edge_tests_created": edge_count,
        "ai_prompt_copy_paste_similarity": ai_sim,
        "student_self_edit_ratio": self_edit_for_rules,
        "student_request_type": req.student_request_type,
        "student_stuck_attempts": stuck,
        "current_scaffolding_tier": tier,
        "code_tracing_passed": tracing["passed"],
    }
    rule_alerts = PedagogicalRuleGuard.evaluate_rules(guard_context)
    is_edge_rule_triggered = any(a["rule_id"] == "RULE_MANDATORY_EDGE_CASE_TEST" for a in rule_alerts)
    is_ai_dep_blocking = any(a["rule_id"] == "RULE_AI_DEPENDENCY_WARNING" and a.get("status") == "ACTIVE_BLOCKING"
                             for a in rule_alerts)
    dep_flag = PedagogicalRuleGuard.is_ai_dependency(ai_sim, self_edit_for_rules)

    rubric_eval = RubricEvaluator.evaluate(
        code_str=req.code_snippet, test_passed_ratio=std_pass_ratio, custom_edge_count=edge_count,
        edge_passed_ratio=edge_pass_ratio, execution_time_ms=float(exec_res.get("execution_time_ms") or 0.0),
        self_edit_ratio=self_edit_for_rules, ai_similarity=ai_sim, code_tracing_passed=tracing["passed"],
        ai_dependency_flag=dep_flag)

    min_edges = PedagogicalRuleGuard.min_edge_tests()
    if not success:
        submission_status = "error"
    elif adaptive and is_ai_dep_blocking:
        submission_status = "code_tracing_required"
    elif adaptive and is_edge_rule_triggered:
        submission_status = "edge_case_required"
    elif std_pass_ratio >= 1.0 and edge_count >= min_edges and edge_pass_ratio >= 0.8:
        submission_status = "passed_mastery"
    elif std_pass_ratio >= 1.0:
        submission_status = "passed"
    else:
        submission_status = "in_progress"

    attempt_number = db.query(Submission).filter(Submission.student_id == str(user.id),
                                                 Submission.task_id == task.id).count() + 1
    enr = enrollment_of(db, RM, user.id)
    tel_record = {**tel, "student_stuck_attempts": stuck, "scaffolding_tier": tier, "adaptation_enabled": adaptive,
                  "code_tracing": tracing, "ai_dependency_flag": dep_flag}
    exec_store = {k: v for k, v in exec_res.items() if k != "stdout"}

    sub_record = Submission(
        student_id=str(user.id), student_name=(u.full_name if u else str(user.id)), task_id=task.id,
        task_title=task.title, code_snippet=req.code_snippet, language="python", status=submission_status,
        attempt_number=attempt_number,
        course_id=enr.course_id if enr else None, study_group=enr.study_group if enr else None,
        experiment_round=enr.experiment_round if enr else None,
        execution_time_ms=float(exec_res.get("execution_time_ms") or 0.0), memory_kb=0.0,
        execution_json=json.dumps(exec_store, ensure_ascii=False, default=str),
        standard_tests_passed=exec_res.get("standard_tests_passed", 0),
        standard_tests_total=exec_res.get("standard_tests_total", 0),
        test_cases_passed_ratio=std_pass_ratio,
        custom_edge_tests_created=edge_count,
        custom_edge_cases=json.dumps(edges, ensure_ascii=False),
        edge_tests_passed=exec_res.get("edge_tests_passed", 0),
        edge_tests_total=exec_res.get("edge_tests_total", 0),
        edge_tests_passed_ratio=edge_pass_ratio,
        is_edge_rule_triggered=is_edge_rule_triggered,
        rule_alerts=json.dumps(rule_alerts, ensure_ascii=False),
        rubric_scores=json.dumps(rubric_eval["domain_scores"], ensure_ascii=False),
        rubric_evidence=json.dumps(rubric_eval["evidence"], ensure_ascii=False),
        scoring_method=rubric_eval["scoring_method"],
        overall_competency_tier=rubric_eval["overall_tier"],
        student_self_edit_ratio=self_edit, ai_similarity=ai_sim,
        typed_chars=tel["typed_chars"], pasted_chars=tel["pasted_chars"], paste_events=tel["paste_events"],
        active_time_s=tel["active_time_s"], idle_gaps=tel["idle_gaps"],
        telemetry_json=json.dumps(tel_record, ensure_ascii=False, default=str),
        code_tracing_passed=tracing["passed"], code_tracing_challenge_id=tracing["challenge_id"],
        affective_state=affect["affective_state"], debug_duration_sec=float(tel["time_on_task_s"]),
    )
    db.add(sub_record)
    db.flush()  # assigns sub_record.id before alert logs reference it

    for alert in rule_alerts:
        db.add(RuleAlertLog(submission_id=sub_record.id, student_id=str(user.id), task_id=task.id,
                            rule_id=alert["rule_id"], severity=alert["severity"], intervention=alert["intervention"],
                            message=alert["message"]))
    _log_affect(db, user.id, task.id, affect)
    log_event(db, RM, user.id, "submit", task.id,
              {"submission_id": sub_record.id, "attempt_number": attempt_number, "status": submission_status,
               "pass_ratio": std_pass_ratio, "edge_tests_valid": edge_count}, commit=False)

    code_tracing_challenge = None
    if adaptive and is_ai_dep_blocking:
        code_tracing_challenge = _create_challenge(db, user.id, task, code=req.code_snippet,
                                                   submission_id=sub_record.id)
    db.commit()

    update_skill_mastery(
        db, user.id, task.category or "Algorithm",
        passed_standard=(std_pass_ratio >= 1.0),
        edge_tests_valid=edge_count,
        ai_dep_triggered=bool(is_ai_dep_blocking),
        tracing_passed=bool(tracing["passed"]),
    )
    refresh_adaptive_assignments(
        db, user.id,
        task_id=task.id,
        passed_standard=(std_pass_ratio >= 1.0),
        edge_tests_valid=edge_count,
        tracing_passed=bool(tracing["passed"]),
    )

    shown_alerts = rule_alerts if adaptive else []
    return {
        "submission_id": sub_record.id,
        "attempt_number": attempt_number,
        "status": submission_status,
        "adaptation_enabled": adaptive,
        "execution": exec_res,
        "edge_analysis": edge_analysis,
        "pedagogical_rule_alerts": shown_alerts,
        "is_edge_rule_triggered": is_edge_rule_triggered and adaptive,
        "is_ai_dependency_triggered": is_ai_dep_blocking and adaptive,
        "code_tracing_challenge": code_tracing_challenge,
        "student_self_edit_ratio": self_edit,
        "ai_prompt_copy_paste_similarity": ai_sim,
        "code_tracing_passed": tracing["passed"],
        "affective_state": affect["affective_state"],
        "telemetry": tel,
        "rubric_assessment": rubric_eval,
    }


@app.get("/api/submissions/{student_id}")
def get_student_submissions(student_id: str, user=Depends(current_user), db=Depends(get_db)):
    security.ensure_self_or_staff(user, student_id)
    subs = db.query(Submission).filter(Submission.student_id == student_id).order_by(Submission.created_at.desc()).all()
    return [{
        "id": s.id, "task_id": s.task_id, "task_title": s.task_title, "status": s.status,
        "attempt_number": s.attempt_number, "test_cases_passed_ratio": s.test_cases_passed_ratio,
        "custom_edge_tests_created": s.custom_edge_tests_created, "is_edge_rule_triggered": s.is_edge_rule_triggered,
        "overall_competency_tier": s.overall_competency_tier,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    } for s in subs]


class CheckinRequest(BaseModel):
    task_id: str = Field(..., min_length=1, max_length=64)
    submission_id: Optional[str] = Field(None, max_length=64)
    mood: int = Field(..., ge=1, le=4)
    perceived_difficulty: Optional[int] = Field(None, ge=1, le=3)
    note: str = Field("", max_length=300)


class CareNoteRequest(BaseModel):
    student_id: str = Field(..., min_length=1, max_length=64)
    kind: str = Field("talk", max_length=32)
    note: str = Field(..., min_length=1, max_length=500)


@app.post("/api/student/checkin")
def save_student_checkin(req: CheckinRequest, user=Depends(current_user), db=Depends(get_db)):
    task = db.query(ProgrammingTask).filter(ProgrammingTask.id == req.task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài tập.")
    sub_id = req.submission_id
    if sub_id:
        sub = db.query(Submission).filter(Submission.id == sub_id, Submission.student_id == user.id).first()
        if not sub:
            sub_id = None
    chk = LearnerCheckin(
        student_id=user.id,
        task_id=req.task_id,
        submission_id=sub_id,
        mood=req.mood,
        perceived_difficulty=req.perceived_difficulty,
        note=req.note.strip() or None,
    )
    db.add(chk)
    db.commit()
    db.refresh(chk)
    log_event(db, RM, user.id, "affect_checkin", req.task_id, payload={
        "mood": req.mood, "perceived_difficulty": req.perceived_difficulty, "submission_id": sub_id,
    })
    return {
        "success": True,
        "id": chk.id,
        "mood": chk.mood,
        "mood_label": CHECKIN_MOODS[chk.mood]["label"],
        "mood_emoji": CHECKIN_MOODS[chk.mood]["emoji"],
        "perceived_difficulty": chk.perceived_difficulty,
        "difficulty_label": CHECKIN_DIFFICULTIES.get(chk.perceived_difficulty, "") if chk.perceived_difficulty else "",
    }


@app.get("/api/student/checkins")
def list_my_checkins(user=Depends(current_user), db=Depends(get_db)):
    rows = (
        db.query(LearnerCheckin)
        .filter(LearnerCheckin.student_id == user.id)
        .order_by(LearnerCheckin.created_at.desc())
        .limit(20)
        .all()
    )
    return [{
        "id": r.id, "task_id": r.task_id, "submission_id": r.submission_id,
        "mood": r.mood, "mood_label": CHECKIN_MOODS.get(r.mood, {}).get("label", ""),
        "mood_emoji": CHECKIN_MOODS.get(r.mood, {}).get("emoji", ""),
        "perceived_difficulty": r.perceived_difficulty,
        "difficulty_label": CHECKIN_DIFFICULTIES.get(r.perceived_difficulty, "") if r.perceived_difficulty else "",
        "note": r.note or "",
        "created_at": r.created_at.isoformat() if r.created_at else None,
    } for r in rows]


@app.get("/api/student/my-behavior")
def get_my_behavior(days: int = Query(30, ge=1, le=180), user=Depends(current_user), db=Depends(get_db)):
    return behavior_profile(db, user.id, days=days)


class SurveySaveRequest(BaseModel):
    answers: Dict[str, int] = Field(default_factory=dict)
    submit: bool = True


@app.get("/api/student/survey/{wave}")
def api_get_student_survey(wave: str, user=Depends(current_user), db=Depends(get_db)):
    w = wave.upper()
    if w not in SV_WAVES:
        raise HTTPException(status_code=404, detail="Đợt khảo sát không tồn tại.")
    return get_survey_response(db, user.id, w)


@app.post("/api/student/survey/{wave}")
def api_save_student_survey(wave: str, req: SurveySaveRequest, user=Depends(current_user), db=Depends(get_db)):
    w = wave.upper()
    if w not in SV_WAVES:
        raise HTTPException(status_code=404, detail="Đợt khảo sát không tồn tại.")
    res = save_survey_response(db, user.id, w, req.answers, submit=req.submit)
    if req.submit:
        log_event(db, RM, user.id, "survey_submit", w, payload={"scores": res["scores"]})
    return {"success": True, **res}


class LearnerProfileRequest(BaseModel):
    goal: Optional[str] = Field(None, max_length=64)
    pace: Optional[str] = Field(None, max_length=32)
    when_stuck: Optional[str] = Field(None, max_length=64)
    daily_min: Optional[int] = Field(None, ge=10, le=240)
    motivation: Optional[int] = Field(None, ge=1, le=5)
    note: Optional[str] = Field(None, max_length=300)


class AdaptAssignRequest(BaseModel):
    student_id: str = Field(..., min_length=1, max_length=64)
    task_id: Optional[str] = Field(None, max_length=64)
    action_type: str = Field("algorithm_practice", max_length=32)
    reason: str = Field(..., min_length=1, max_length=500)


@app.get("/api/student/skills")
def api_get_student_skills(user=Depends(current_user), db=Depends(get_db)):
    data = skills_progress(db, user.id)
    if not adaptation_enabled(db, RM, user.id):
        data["recommended_task"] = None
    return data


@app.get("/api/student/profile")
def api_get_student_profile(user=Depends(current_user), db=Depends(get_db)):
    return get_learner_profile(db, user.id)


@app.post("/api/student/profile")
def api_save_student_profile(req: LearnerProfileRequest, user=Depends(current_user), db=Depends(get_db)):
    return {"success": True, **save_learner_profile(db, user.id, req.model_dump())}


# ------------------------------------------------------------------------------
# Teacher portal (HITL)
# ------------------------------------------------------------------------------

@app.get("/api/teacher/care-board")
def get_teacher_care_board(user=Depends(staff_user), db=Depends(get_db)):
    return compute_student_care_board(db)


@app.get("/api/teacher/student-profile/{student_id}")
def get_teacher_student_behavior(student_id: str, days: int = Query(30, ge=1, le=180),
                                 user=Depends(staff_user), db=Depends(get_db)):
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")
    return {
        "student_id": student.id,
        "username": student.username,
        "full_name": student.full_name,
        **behavior_profile(db, student.id, days=days),
    }


@app.get("/api/teacher/learner-model/{student_id}")
def api_get_teacher_learner_model(student_id: str, user=Depends(staff_user), db=Depends(get_db)):
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")
    return {"username": student.username, "full_name": student.full_name, **build_learner_model_6d(db, student.id)}


@app.post("/api/teacher/adapt-assign")
def api_teacher_adapt_assign(req: AdaptAssignRequest, user=Depends(staff_user), db=Depends(get_db)):
    student = db.query(User).filter(User.id == req.student_id, User.role == "student").first()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")
    res = assign_adaptive_task(
        db, user.id, student.id, task_id=req.task_id, action_type=req.action_type, reason=req.reason
    )
    audit(db, RM, user.id, "ADAPT_ASSIGNED", "student", student.id,
          after={"action_type": res["action_type"], "task_id": req.task_id})
    return {"success": True, **res}


@app.post("/api/teacher/care-notes")
def add_teacher_care_note(req: CareNoteRequest, user=Depends(staff_user), db=Depends(get_db)):
    student = db.query(User).filter(User.id == req.student_id, User.role == "student").first()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")
    kind = req.kind if req.kind in CARE_KINDS else "other"
    board = compute_student_care_board(db)
    risk = next((r["level"] for r in board["rows"] if r["student_id"] == student.id), "amber")
    note = CareNote(
        student_id=student.id,
        author_id=user.id,
        kind=kind,
        note=req.note.strip(),
        risk_level_at_note=risk,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    audit(db, RM, user.id, "CARE_NOTE_ADDED", "student", student.id, after={"kind": kind, "risk": risk})
    return {
        "success": True,
        "id": note.id,
        "student_id": note.student_id,
        "kind": note.kind,
        "kind_label": CARE_KINDS[note.kind],
        "risk_level_at_note": note.risk_level_at_note,
        "created_at": note.created_at.strftime("%Y-%m-%d %H:%M") if note.created_at else "",
    }


@app.get("/api/teacher/export-checkins.csv")
def export_checkins_csv(user=Depends(staff_user), db=Depends(get_db)):
    ok = consenting_user_ids(db, RM)
    checkins = [c for c in db.query(LearnerCheckin).order_by(LearnerCheckin.created_at).all() if c.student_id in ok]
    cols = ["participant_id", "task_id", "submission_id", "mood", "mood_label", "perceived_difficulty", "note", "created_at"]
    rows = [{
        "participant_id": c.student_id,
        "task_id": c.task_id,
        "submission_id": c.submission_id,
        "mood": c.mood,
        "mood_label": CHECKIN_MOODS.get(c.mood, {}).get("label", ""),
        "perceived_difficulty": c.perceived_difficulty,
        "note": c.note or "",
        "created_at": c.created_at,
    } for c in checkins]
    audit(db, RM, user.id, "EXPORT_CHECKINS", "export", None, after={"rows": len(rows)})
    text = rx.to_csv(rows, cols, pseudonymize_columns=["participant_id"])
    return rx.csv_response(text, "spss_prog_eval_checkins.csv")


@app.get("/api/teacher/export-survey.csv")
def export_survey_csv(user=Depends(staff_user), db=Depends(get_db)):
    ok = consenting_user_ids(db, RM)
    recs = [
        r for r in db.query(SurveyResponse).filter(SurveyResponse.submitted_at.isnot(None))
        .order_by(SurveyResponse.wave, SurveyResponse.submitted_at).all()
        if r.student_id in ok
    ]
    cols = ["participant_id", "wave", "submitted_at", *ALL_CONSTRUCT_CODES, "alerts_count"]
    rows = []
    for r in recs:
        sc = _loads(r.scores_json, {})
        al = _loads(r.alerts_json, [])
        row = {"participant_id": r.student_id, "wave": r.wave, "submitted_at": r.submitted_at, "alerts_count": len(al)}
        for c in ALL_CONSTRUCT_CODES:
            row[c] = sc.get(c)
        rows.append(row)
    audit(db, RM, user.id, "EXPORT_SURVEY", "export", None, after={"rows": len(rows)})
    text = rx.to_csv(rows, cols, pseudonymize_columns=["participant_id"])
    return rx.csv_response(text, "spss_prog_eval_survey_3wave.csv")


@app.get("/api/teacher/class-report")
def api_get_class_report(
    course_id: Optional[int] = Query(None),
    study_group: Optional[str] = Query(None),
    user=Depends(staff_user),
    db=Depends(get_db),
):
    return class_report_data(db, course_id=course_id, study_group=study_group)


@app.get("/api/teacher/class-report.csv")
def api_export_class_report_csv(
    course_id: Optional[int] = Query(None),
    study_group: Optional[str] = Query(None),
    user=Depends(staff_user),
    db=Depends(get_db),
):
    ok = consenting_user_ids(db, RM)
    rep = class_report_data(db, course_id=course_id, study_group=study_group)
    cols = [
        "participant_id", "study_group", "submissions_count", "tasks_passed",
        "avg_tests_passed_ratio", "avg_edge_tests", "avg_rubric_score",
        "ai_dependency_count", "tracing_passed_count", "rank", "comment",
    ]
    rows = [{
        "participant_id": r["student_id"],
        "study_group": r["study_group"],
        "submissions_count": r["submissions_count"],
        "tasks_passed": r["tasks_passed"],
        "avg_tests_passed_ratio": r["avg_tests_passed_ratio"],
        "avg_edge_tests": r["avg_edge_tests"],
        "avg_rubric_score": r["avg_rubric_score"],
        "ai_dependency_count": r["ai_dependency_count"],
        "tracing_passed_count": r["tracing_passed_count"],
        "rank": r["rank"]["label"],
        "comment": r["comment"],
    } for r in rep["rows"] if r["student_id"] in ok]
    audit(db, RM, user.id, "EXPORT_CLASS_REPORT", "export", None, after={"rows": len(rows)})
    text = rx.to_csv(rows, cols, pseudonymize_columns=["participant_id"])
    return rx.csv_response(text, "spss_prog_eval_class_report.csv")

@app.get("/api/teacher/summary")
def get_teacher_summary(user=Depends(staff_user), db=Depends(get_db)):
    subs = db.query(Submission).all()
    total_subs = len(subs)
    edge_rule_triggers = db.query(RuleAlertLog).filter(RuleAlertLog.rule_id == "RULE_MANDATORY_EDGE_CASE_TEST").count()
    ai_dep_triggers = db.query(RuleAlertLog).filter(RuleAlertLog.rule_id == "RULE_AI_DEPENDENCY_WARNING",
                                                    RuleAlertLog.intervention == "TRIGGER_CODE_TRACING_CHALLENGE").count()
    code_tracing_passed_count = db.query(CodeTracingLog).filter(CodeTracingLog.passed == True).count()  # noqa: E712
    affect_counts = {k: sum(1 for s in subs if (s.affective_state or "ENGAGED_FLOW") == k)
                     for k in ("ENGAGED_FLOW", "CONFUSED_STRUGGLING", "FRUSTRATED_STUCK")}
    avg_edges = sum((s.custom_edge_tests_created or 0) for s in subs) / max(total_subs, 1)
    avg_ai_sim = sum((s.ai_similarity or 0.0) for s in subs) / max(total_subs, 1)
    ratios = [s.student_self_edit_ratio for s in subs if s.student_self_edit_ratio is not None]
    avg_self_edit = sum(ratios) / len(ratios) if ratios else None
    cache: Dict[str, Any] = {}
    recent = []
    for s in sorted(subs, key=lambda x: x.created_at or datetime.datetime.min, reverse=True)[:15]:
        exp = _sub_experiment(db, s, cache)
        recent.append({
            "id": s.id, "student_id": s.student_id, "student_name": s.student_name, "task_title": s.task_title,
            "status": s.status, "attempt_number": s.attempt_number, "study_group": exp["study_group"],
            "test_cases_passed_ratio": s.test_cases_passed_ratio or 0.0,
            "custom_edge_tests_created": s.custom_edge_tests_created or 0,
            "is_edge_rule_triggered": bool(s.is_edge_rule_triggered),
            "ai_similarity": round((s.ai_similarity or 0.0) * 100, 1),
            "student_self_edit_ratio": None if s.student_self_edit_ratio is None else round(s.student_self_edit_ratio * 100, 1),
            "code_tracing_passed": bool(s.code_tracing_passed),
            "affective_state": s.affective_state or "ENGAGED_FLOW",
            "debug_duration_sec": s.debug_duration_sec or 0.0, "tier": s.overall_competency_tier,
            "created_at": s.created_at.strftime("%Y-%m-%d %H:%M:%S") if s.created_at else "",
        })
    return {
        "total_submissions": total_subs,
        "average_custom_edges_per_sub": round(avg_edges, 2),
        "edge_rule_triggers_count": edge_rule_triggers,
        "ai_dependency_alerts_count": ai_dep_triggers,
        "code_tracing_passed_count": code_tracing_passed_count,
        "average_ai_similarity_percent": round(avg_ai_sim * 100, 1),
        "average_self_edit_percent": None if avg_self_edit is None else round(avg_self_edit * 100, 1),
        "affective_summary": affect_counts,
        "recent_submissions": recent,
    }


_FLAG_ALIASES = {"ai_dependency": "RULE_AI_DEPENDENCY_WARNING", "edge": "RULE_MANDATORY_EDGE_CASE_TEST",
                 "scaffolding": "RULE_SCAFFOLDING_TIER_CONTROL", "no_code": "RULE_NO_DIRECT_CODE_SOLUTION"}


def _filtered_submissions(db, course_id, study_group, task_id, flag, pending_for):
    q = db.query(Submission)
    if task_id:
        q = q.filter(Submission.task_id == task_id)
    subs = q.order_by(Submission.created_at.desc()).all()
    cache: Dict[str, Any] = {}
    reviews = _latest_reviews(db, [s.id for s in subs])
    out = []
    for s in subs:
        exp = _sub_experiment(db, s, cache)
        if course_id is not None and exp["course_id"] != course_id:
            continue
        if study_group and (exp["study_group"] or "") != study_group.upper():
            continue
        flags = _flags_of(s)
        if flag:
            want = _FLAG_ALIASES.get(flag, flag)
            if want in ("error", "code_tracing_required", "edge_case_required"):
                if s.status != want:
                    continue
            elif want not in flags:
                continue
        rv = reviews.get(s.id, {})
        if pending_for and pending_for in rv:
            continue
        out.append((s, exp, flags, rv))
    return out


@app.get("/api/teacher/submissions")
def teacher_list_submissions(course_id: Optional[int] = None, study_group: Optional[str] = Query(None, max_length=20),
                             task_id: Optional[str] = Query(None, max_length=64), flag: Optional[str] = Query(None, max_length=64),
                             pending_for: Optional[str] = Query(None, pattern="^(primary|secondary)$"),
                             limit: int = Query(200, ge=1, le=2000), user=Depends(staff_user), db=Depends(get_db)):
    courses = _course_lookup(db)
    rows = _filtered_submissions(db, course_id, study_group, task_id, flag, pending_for)[:limit]
    return [{
        "id": s.id, "student_id": s.student_id, "student_name": s.student_name, "task_id": s.task_id,
        "task_title": s.task_title, "status": s.status, "attempt_number": s.attempt_number,
        "course_id": exp["course_id"], "course_code": courses.get(exp["course_id"]), "study_group": exp["study_group"],
        "experiment_round": exp["experiment_round"], "flags": flags, "tier": s.overall_competency_tier,
        "ai_scores": _loads(s.rubric_scores, {}), "test_cases_passed_ratio": s.test_cases_passed_ratio,
        "reviewed_primary": "primary" in rv, "reviewed_secondary": "secondary" in rv,
        "created_at": _iso(s.created_at),
    } for s, exp, flags, rv in rows]


@app.get("/api/teacher/reviews/pending")
def teacher_pending_reviews(course_id: Optional[int] = None, study_group: Optional[str] = Query(None, max_length=20),
                            task_id: Optional[str] = Query(None, max_length=64), flag: Optional[str] = Query(None, max_length=64),
                            rater_role: str = Query("primary", pattern="^(primary|secondary)$"),
                            user=Depends(staff_user), db=Depends(get_db)):
    return teacher_list_submissions(course_id, study_group, task_id, flag, rater_role, 500, user, db)


@app.get("/api/teacher/submissions/{sub_id}")
def teacher_submission_detail(sub_id: str, user=Depends(staff_user), db=Depends(get_db)):
    s = db.query(Submission).filter(Submission.id == sub_id).first()
    if not s:
        raise HTTPException(404, "Không tìm thấy bài nộp.")
    exp = _sub_experiment(db, s, {})
    alerts = db.query(RuleAlertLog).filter(RuleAlertLog.submission_id == s.id).all()
    traces = (db.query(CodeTracingLog).filter(CodeTracingLog.student_id == s.student_id, CodeTracingLog.task_id == s.task_id)
              .order_by(CodeTracingLog.created_at).all())
    L = RM.LLMInteractionLog
    llm = (db.query(L).filter(L.user_id == s.student_id, L.object_id == s.task_id).order_by(L.created_at).all())
    reviews = db.query(RubricReview).filter(RubricReview.submission_id == s.id).order_by(RubricReview.created_at).all()
    audit(db, RM, user.id, "VIEW_SUBMISSION", "submission", s.id)
    return {
        "id": s.id, "student_id": s.student_id, "student_name": s.student_name, "task_id": s.task_id,
        "task_title": s.task_title, "status": s.status, "attempt_number": s.attempt_number,
        "study_group": exp["study_group"], "experiment_round": exp["experiment_round"], "course_id": exp["course_id"],
        "created_at": _iso(s.created_at), "code_snippet": s.code_snippet,
        "execution": _loads(s.execution_json, {}), "custom_edge_cases": _loads(s.custom_edge_cases, []),
        "telemetry": _loads(s.telemetry_json, {}),
        "metrics": {"test_cases_passed_ratio": s.test_cases_passed_ratio, "custom_edge_tests_valid": s.custom_edge_tests_created,
                    "edge_tests_passed_ratio": s.edge_tests_passed_ratio, "student_self_edit_ratio": s.student_self_edit_ratio,
                    "ai_similarity": s.ai_similarity, "code_tracing_passed": bool(s.code_tracing_passed),
                    "affective_state": s.affective_state, "time_on_task_s": s.debug_duration_sec},
        "ai_rubric": {"scores": _loads(s.rubric_scores, {}), "evidence": _loads(s.rubric_evidence, {}),
                      "scoring_method": s.scoring_method, "tier": s.overall_competency_tier,
                      "labels": RubricEvaluator.domain_labels()},
        "rule_alerts": [{"rule_id": a.rule_id, "severity": a.severity, "intervention": a.intervention,
                         "message": a.message, "created_at": _iso(a.created_at)} for a in alerts],
        "tracing_logs": [{"id": t.id, "challenge_id": t.challenge_id, "passed": bool(t.passed),
                          "score_percent": t.score_percent, "created_at": _iso(t.created_at)} for t in traces],
        "llm_log": [{"id": r.id, "agent_role": r.agent_role, "response": r.response, "fallback": bool(r.fallback),
                     "blocked": bool(r.blocked), "block_reason": r.block_reason, "created_at": _iso(r.created_at)}
                    for r in llm],
        "reviews": [_review_dict(r, db) for r in reviews],
    }


@app.post("/api/teacher/submissions/{sub_id}/reviews")
def teacher_post_review(sub_id: str, body: ReviewIn, user=Depends(staff_user), db=Depends(get_db)):
    """HITL review: stores teacher scores separately (AI scores on the submission stay untouched), audit-logged."""
    s = db.query(Submission).filter(Submission.id == sub_id).first()
    if not s:
        raise HTTPException(404, "Không tìm thấy bài nộp.")
    other_role = "secondary" if body.rater_role == "primary" else "primary"
    clash = db.query(RubricReview).filter(RubricReview.submission_id == s.id, RubricReview.rater_role == other_role,
                                          RubricReview.rater_id == str(user.id)).first()
    if clash:
        raise HTTPException(409, "Một giảng viên không thể vừa là người chấm chính vừa là người chấm độc lập cho cùng bài.")
    ai_scores = _loads(s.rubric_scores, {})
    scores: Dict[str, Optional[float]] = {}
    given = {str(k).upper(): v for k, v in (body.scores or {}).items()}
    for d in DOMAINS:
        v = given.get(d)
        if v is None and body.decision == "accept":
            v = ai_scores.get(d)
        if v is not None:
            v = float(v)
            if not 1.0 <= v <= 4.0:
                raise HTTPException(422, f"Điểm {d} phải nằm trong khoảng 1.0 – 4.0.")
        scores[d] = v
    if body.decision == "adjust" and any(scores[d] is None for d in DOMAINS):
        raise HTTPException(422, "Điều chỉnh điểm cần đủ điểm D1–D6.")
    if body.decision in ("adjust", "reject") and not (body.reason or "").strip():
        raise HTTPException(422, "Vui lòng ghi lý do khi điều chỉnh hoặc bác bỏ đánh giá AI.")
    rv = RubricReview(submission_id=s.id, rater_id=str(user.id), rater_role=body.rater_role, decision=body.decision,
                      reason=(body.reason or "").strip(), **{f"d{i}": scores[f"D{i}"] for i in range(1, 7)})
    db.add(rv)
    db.flush()
    audit(db, RM, user.id, "RUBRIC_REVIEW", "submission", s.id, before={"ai_scores": ai_scores},
          after={"review_id": rv.id, "rater_role": body.rater_role, "decision": body.decision, "scores": scores},
          reason=rv.reason, commit=False)
    db.commit()
    return {"success": True, "review": _review_dict(rv, db), "ai_scores_unchanged": _loads(s.rubric_scores, {})}


@app.get("/api/teacher/reviews/agreement")
def teacher_review_agreement(course_id: Optional[int] = None, task_id: Optional[str] = Query(None, max_length=64),
                             user=Depends(staff_user), db=Depends(get_db)):
    """Percent agreement + quadratic-weighted Cohen's kappa per domain (latest primary vs latest secondary review)."""
    rows = _filtered_submissions(db, course_id, None, task_id, None, None)
    pairs = [(rv["primary"].scores(), rv["secondary"].scores()) for s, exp, flags, rv in rows
             if "primary" in rv and "secondary" in rv]
    return {"submissions_with_both_reviews": len(pairs), "domains": agreement_report(pairs, DOMAINS),
            "method": "Điểm 1.0–4.0 làm tròn về mức 1..4; kappa trọng số bậc hai (quadratic)."}


# ------------------------------------------------------------------------------
# Research export (SPSS / SmartPLS)
# ------------------------------------------------------------------------------

EXPORT_CODEBOOK = [
    {"name": "participant_id", "label": "Mã nghiên cứu ẩn danh (HMAC của user id)", "type": "string", "values": "P-xxxxxxxxxx", "source": "submissions.student_id"},
    {"name": "submission_id", "label": "Mã bài nộp", "type": "string", "values": "", "source": "submissions.id"},
    {"name": "study_group", "label": "Nhóm thực nghiệm", "type": "nominal", "values": "EXPERIMENTAL|CONTROL", "source": "submissions.study_group / study_enrollments"},
    {"name": "experiment_round", "label": "Vòng thực nghiệm", "type": "integer", "values": "", "source": "study_enrollments"},
    {"name": "course_code", "label": "Mã học phần", "type": "string", "values": "", "source": "study_courses.code"},
    {"name": "task_id", "label": "Mã bài toán", "type": "string", "values": "", "source": "submissions.task_id"},
    {"name": "attempt_number", "label": "Lần nộp thứ (theo người dùng + bài)", "type": "integer", "values": ">=1", "source": "submissions"},
    {"name": "status", "label": "Trạng thái bài nộp", "type": "nominal", "values": "passed_mastery|passed|in_progress|edge_case_required|code_tracing_required|error", "source": "submissions"},
    {"name": "tests_passed_ratio", "label": "Tỷ lệ đạt test chuẩn (gồm test ẩn)", "type": "ratio", "values": "0..1", "source": "sandbox"},
    {"name": "edge_tests_valid", "label": "Số test biên hợp lệ, phân biệt", "type": "integer", "values": ">=0", "source": "sandbox + lời giải mẫu"},
    {"name": "edge_passed_ratio", "label": "Tỷ lệ test biên hợp lệ mà mã sinh viên đạt", "type": "ratio", "values": "0..1", "source": "sandbox"},
    {"name": "edge_rule_triggered", "label": "RULE_MANDATORY_EDGE_CASE_TEST kích hoạt", "type": "binary", "values": "0|1", "source": "rule guard"},
    {"name": "ai_similarity", "label": "Độ tương đồng tối đa với phản hồi LLM sinh viên nhận được", "type": "ratio", "values": "0..1", "source": "server telemetry"},
    {"name": "self_edit_ratio", "label": "typed/(typed+pasted); trống nếu không có dữ liệu", "type": "ratio", "values": "0..1", "source": "server telemetry"},
    {"name": "typed_chars", "label": "Số ký tự gõ phím", "type": "integer", "values": "", "source": "event_logs edit(+input)"},
    {"name": "pasted_chars", "label": "Số ký tự dán", "type": "integer", "values": "", "source": "event_logs edit(paste|drop)"},
    {"name": "paste_events", "label": "Số lần dán", "type": "integer", "values": "", "source": "event_logs"},
    {"name": "active_time_s", "label": "Thời gian hoạt động (giây, bỏ khoảng nghỉ > 45s)", "type": "scale", "values": "", "source": "event_logs"},
    {"name": "time_on_task_s", "label": "Thời gian làm bài tính từ task_open (giây)", "type": "scale", "values": "", "source": "event_logs"},
    {"name": "idle_gaps", "label": "Số khoảng nghỉ > 45s", "type": "integer", "values": "", "source": "event_logs"},
    {"name": "stuck_attempts", "label": "Số lần chạy/nộp thất bại liên tiếp", "type": "integer", "values": "", "source": "run_logs + submissions"},
    {"name": "rule_flags", "label": "Các quy tắc sư phạm kích hoạt (phân tách ;)", "type": "string", "values": "", "source": "rule guard"},
    {"name": "ai_dependency_flag", "label": "Điều kiện RULE_AI_DEPENDENCY_WARNING thỏa", "type": "binary", "values": "0|1", "source": "rule guard"},
    {"name": "code_tracing_passed", "label": "Đạt Code Tracing sau cảnh báo phụ thuộc AI", "type": "binary", "values": "0|1", "source": "code_tracing_logs"},
    {"name": "affective_state", "label": "Trạng thái cảm xúc ước lượng (heuristic)", "type": "nominal", "values": "ENGAGED_FLOW|CONFUSED_STRUGGLING|FRUSTRATED_STUCK", "source": "server telemetry"},
    {"name": "execution_time_ms", "label": "Tổng thời gian chạy test (ms)", "type": "scale", "values": "", "source": "sandbox"},
] + [{"name": f"AI_{d}", "label": f"Điểm AI (heuristic_v1) miền {d}", "type": "scale", "values": "1..4", "source": "rubric_evaluator"} for d in DOMAINS] + [
    {"name": "AI_mean", "label": "Điểm AI trung bình", "type": "scale", "values": "1..4", "source": "rubric_evaluator"},
    {"name": "competency_tier", "label": "Xếp loại AI", "type": "ordinal", "values": "NOVICE|DEVELOPING|PROFICIENT|EXPERT", "source": "rubric_evaluator"},
    {"name": "scoring_method", "label": "Phương pháp chấm tự động", "type": "string", "values": "heuristic_v1", "source": "submissions"},
] + [{"name": f"T1_{d}", "label": f"Điểm giảng viên chấm chính miền {d}", "type": "scale", "values": "1..4", "source": "rubric_reviews(primary)"} for d in DOMAINS] + [
    {"name": "T1_decision", "label": "Quyết định HITL người chấm chính", "type": "nominal", "values": "accept|adjust|reject", "source": "rubric_reviews"},
] + [{"name": f"T2_{d}", "label": f"Điểm người chấm độc lập miền {d}", "type": "scale", "values": "1..4", "source": "rubric_reviews(secondary)"} for d in DOMAINS] + [
    {"name": "T2_decision", "label": "Quyết định HITL người chấm độc lập", "type": "nominal", "values": "accept|adjust|reject", "source": "rubric_reviews"},
    {"name": "created_at", "label": "Thời điểm nộp (UTC)", "type": "datetime", "values": "ISO 8601", "source": "submissions"},
]
EXPORT_COLUMNS = [v["name"] for v in EXPORT_CODEBOOK]


@app.get("/api/teacher/export-spss")
def export_spss_csv(user=Depends(staff_user), db=Depends(get_db)):
    """One row per submission of CONSENTING users, pseudonymised (participant_id), no names."""
    ok = consenting_user_ids(db, RM)
    subs = [s for s in db.query(Submission).order_by(Submission.created_at).all() if s.student_id in ok]
    reviews = _latest_reviews(db, [s.id for s in subs])
    courses = _course_lookup(db)
    cache: Dict[str, Any] = {}
    rows = []
    for s in subs:
        exp = _sub_experiment(db, s, cache)
        scores = _loads(s.rubric_scores, {})
        tel = _loads(s.telemetry_json, {})
        rv = reviews.get(s.id, {})
        vals = [v for v in scores.values() if isinstance(v, (int, float))]
        row = {
            "participant_id": s.student_id, "submission_id": s.id, "study_group": exp["study_group"],
            "experiment_round": exp["experiment_round"], "course_code": courses.get(exp["course_id"]),
            "task_id": s.task_id, "attempt_number": s.attempt_number, "status": s.status,
            "tests_passed_ratio": s.test_cases_passed_ratio, "edge_tests_valid": s.custom_edge_tests_created,
            "edge_passed_ratio": s.edge_tests_passed_ratio, "edge_rule_triggered": bool(s.is_edge_rule_triggered),
            "ai_similarity": s.ai_similarity, "self_edit_ratio": s.student_self_edit_ratio,
            "typed_chars": s.typed_chars, "pasted_chars": s.pasted_chars, "paste_events": s.paste_events,
            "active_time_s": s.active_time_s, "time_on_task_s": s.debug_duration_sec, "idle_gaps": s.idle_gaps,
            "stuck_attempts": tel.get("student_stuck_attempts"), "rule_flags": ";".join(_flags_of(s)),
            "ai_dependency_flag": bool(tel.get("ai_dependency_flag")), "code_tracing_passed": bool(s.code_tracing_passed),
            "affective_state": s.affective_state, "execution_time_ms": s.execution_time_ms,
            "AI_mean": round(sum(vals) / len(vals), 3) if vals else None, "competency_tier": s.overall_competency_tier,
            "scoring_method": s.scoring_method, "created_at": s.created_at,
        }
        for d in DOMAINS:
            row[f"AI_{d}"] = scores.get(d)
        for prefix, role in (("T1", "primary"), ("T2", "secondary")):
            r = rv.get(role)
            sc = r.scores() if r else {}
            for d in DOMAINS:
                row[f"{prefix}_{d}"] = sc.get(d)
            row[f"{prefix}_decision"] = r.decision if r else None
        rows.append(row)
    audit(db, RM, user.id, "EXPORT_SUBMISSIONS", "export", None, after={"rows": len(rows)})
    text = rx.to_csv(rows, EXPORT_COLUMNS, pseudonymize_columns=["participant_id"])
    return rx.csv_response(text, "spss_prog_eval_submissions.csv")


@app.get("/api/teacher/export-spss/codebook.csv")
@app.get("/api/teacher/codebook.csv")
def export_codebook(user=Depends(staff_user)):
    return rx.csv_response(rx.codebook_csv(EXPORT_CODEBOOK), "codebook_prog_eval_submissions.csv")


# ------------------------------------------------------------------------------
# PDF report
# ------------------------------------------------------------------------------

@app.get("/api/teacher/export-pdf/{sub_id}")
def export_submission_pdf(sub_id: str, user=Depends(staff_user), db=Depends(get_db)):
    """Báo cáo PDF A4 cho MỘT bài nộp thật (id bài nộp, mã sinh viên -> bài mới nhất, hoặc 'latest'). Không có -> 404."""
    q = db.query(Submission)
    if sub_id == "latest":
        sub = q.order_by(Submission.created_at.desc()).first()
    else:
        sub = (q.filter((Submission.id == sub_id) | (Submission.student_id == sub_id))
               .order_by(Submission.created_at.desc()).first())
    if not sub:
        raise HTTPException(404, "Không tìm thấy bài nộp.")
    scores = _loads(sub.rubric_scores, {})
    vals = [v for v in scores.values() if isinstance(v, (int, float))]
    tel = _loads(sub.telemetry_json, {})
    exp = _sub_experiment(db, sub, {})
    latest_review = (db.query(RubricReview).filter(RubricReview.submission_id == sub.id)
                     .order_by(RubricReview.created_at.desc(), RubricReview.id.desc()).first())
    data = {
        "student_id": sub.student_id, "student_name": sub.student_name or sub.student_id,
        "task_title": sub.task_title or sub.task_id, "submitted_at": sub.created_at,
        "attempt_number": sub.attempt_number, "course_label": _course_lookup(db).get(exp["course_id"]),
        "tests_passed_ratio": sub.test_cases_passed_ratio if sub.test_cases_passed_ratio is not None else 0.0,
        "standard_tests_passed": sub.standard_tests_passed, "standard_tests_total": sub.standard_tests_total,
        "custom_edge_tests_created": sub.custom_edge_tests_created or 0,
        "edge_passed_ratio": sub.edge_tests_passed_ratio if sub.edge_tests_passed_ratio is not None else 0.0,
        "min_edge_tests": PedagogicalRuleGuard.min_edge_tests(),
        "execution_time_ms": sub.execution_time_ms or 0.0,
        "self_edit_ratio": sub.student_self_edit_ratio,          # already 0..1 (or None)
        "ai_similarity": sub.ai_similarity or 0.0,               # already 0..1
        "ai_dependency_flag": bool(tel.get("ai_dependency_flag")),
        "code_tracing_passed": bool(sub.code_tracing_passed),
        "affective_state": sub.affective_state, "time_on_task_s": sub.debug_duration_sec,
        "competency_tier": sub.overall_competency_tier,
        "overall_score": (sum(vals) / len(vals)) if vals else None,
        "rubric_scores": scores, "domain_labels": RubricEvaluator.domain_labels(),
        "scoring_method": sub.scoring_method, "framework_id": RubricEvaluator.RUBRIC["framework_id"],
        "teacher_review": _review_dict(latest_review, db),
        "behavior_profile": behavior_profile(db, sub.student_id),
        "allow_ai_narrative": True,
    }
    try:
        pdf_bytes = generate_student_competency_pdf(data)
    except ReportUnavailable as e:
        raise HTTPException(503, str(e))
    audit(db, RM, user.id, "EXPORT_PDF", "submission", sub.id)
    safe_name = "".join(ch for ch in str(sub.id) if ch.isalnum() or ch in "_-")
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="Bao_Cao_Nang_Luc_{safe_name}.pdf"'})


# ------------------------------------------------------------------------------
# Web IDE HTML Interface
# ------------------------------------------------------------------------------

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử | NCS Nguyễn Trọng Nhân</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.13/codemirror.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.13/theme/monokai.min.css">
  <script src="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.13/codemirror.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.13/mode/python/python.min.js"></script>
  <style>
    .CodeMirror { height: 380px; font-size: 14px; font-family: 'Consolas', 'Courier New', monospace; border-radius: 0.5rem; }
    .badge-edge { background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); }
    .badge-success { background: linear-gradient(135deg, #10b981 0%, #059669 100%); }
  </style>
</head>
<body class="bg-slate-900 text-slate-100 min-h-screen flex flex-col font-sans">

  <!-- Top Navbar with Telemetry HUD -->
  <header class="bg-slate-800/90 backdrop-blur border-b border-slate-700 px-6 py-3 flex items-center justify-between sticky top-0 z-40">
    <div class="flex items-center space-x-4">
      <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/30 text-white font-bold text-lg">
        <i class="fa-solid fa-code"></i>
      </div>
      <div>
        <h1 class="text-base font-bold text-white flex items-center gap-2">
          Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử
          <span class="px-2 py-0.5 text-xs bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 rounded-full font-medium">prog_eval_agent</span>
        </h1>
        <p class="text-xs text-slate-400">NCS Nguyễn Trọng Nhân • ĐH Sư phạm - ĐH Đà Nẵng • Khung Rubric PROG-COMP-AI-SPTH-2026</p>
      </div>
    </div>

    <!-- Live Telemetry Status Bar (Checklist 1 & 3 Focus) -->
    <div id="telemetryHud" class="hidden xl:flex items-center space-x-2 bg-slate-950/70 px-3 py-1.5 rounded-xl border border-slate-700/80 text-xs">
      <!-- Self Edit Ratio -->
      <div class="flex items-center gap-1.5 px-2 py-1 rounded bg-slate-800/80 border border-slate-700">
        <span class="text-slate-400">Tự gõ:</span>
        <strong id="hudSelfEdit" class="text-emerald-400 font-mono">—</strong>
      </div>
      <!-- AI Similarity Ratio -->
      <div class="flex items-center gap-1.5 px-2 py-1 rounded bg-slate-800/80 border border-slate-700">
        <span class="text-slate-400">Tương đồng AI:</span>
        <strong id="hudAiSim" class="text-slate-300 font-mono">0%</strong>
      </div>
      <!-- Affective State Non-invasive Badge -->
      <div id="hudAffectBadge" class="flex items-center gap-1.5 px-2.5 py-1 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-semibold">
        <i class="fa-solid fa-brain"></i>
        <span id="hudAffectText">Tập trung (Flow)</span>
      </div>
      <!-- Debug Duration Timer -->
      <div class="flex items-center gap-1.5 px-2 py-1 rounded bg-slate-800/80 border border-slate-700 text-slate-400">
        <i class="fa-solid fa-stopwatch text-indigo-400"></i>
        <span id="hudDebugTimer" class="font-mono text-slate-200">00:00</span>
      </div>
    </div>

    <!-- Right Controls -->
    <div class="flex items-center space-x-3">
      <button id="aiAssistantBtn" onclick="openAiAssistantModal()" class="hidden bg-indigo-600/30 hover:bg-indigo-600/50 text-indigo-300 border border-indigo-500/40 px-3 py-1.5 rounded-lg text-xs font-semibold transition flex items-center gap-1.5">
        <i class="fa-solid fa-robot text-indigo-400"></i> Hỏi AI Socratic
      </button>
      <div class="bg-slate-700/60 rounded-lg px-3 py-1.5 flex items-center gap-2 border border-slate-600 text-xs">
        <i class="fa-solid fa-user-graduate text-emerald-400"></i>
        <span>SV: <strong id="studentName"></strong> (<span id="studentId" class="text-slate-300"></span>)</span>
      </div>
      <a id="teacherLink" href="/teacher" class="hidden bg-slate-700 hover:bg-slate-600 text-slate-200 px-3 py-1.5 rounded-lg text-xs font-medium transition flex items-center gap-1.5 border border-slate-600">
        <i class="fa-solid fa-chalkboard-user text-amber-400"></i> Cổng Giảng viên HITL
      </a>
      <button onclick="logout()" class="bg-rose-600/30 hover:bg-rose-600/50 text-rose-200 px-3 py-1.5 rounded-lg text-xs font-semibold border border-rose-500/40 flex items-center gap-1.5">
        <i class="fa-solid fa-right-from-bracket"></i> Đăng xuất
      </button>
    </div>
  </header>

  <!-- Main IDE Workspace -->
  <main class="flex-1 grid grid-cols-12 gap-4 p-4 overflow-hidden">

    <!-- LEFT COLUMN: Problem Description, Constraints, & Rubrics (5 cols) -->
    <div class="col-span-12 lg:col-span-5 flex flex-col gap-4 overflow-y-auto max-h-[calc(100vh-5.5rem)] pr-1">
      
      <!-- Task Selection Card -->
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4 shadow-sm">
        <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Chọn Bài toán Lập trình</label>
        <select id="taskSelect" onchange="loadTask(this.value)" class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500 font-medium">
          <!-- Populated by JS -->
        </select>
      </div>

      <!-- Problem Detail Card -->
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-5 flex-1 shadow-sm flex flex-col">
        <div class="flex items-center justify-between mb-3">
          <span id="taskCategory" class="px-2.5 py-0.5 rounded text-xs font-semibold bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">Thuật toán</span>
          <span id="taskDifficulty" class="px-2.5 py-0.5 rounded text-xs font-semibold bg-amber-500/20 text-amber-300 border border-amber-500/30">Medium</span>
        </div>
        <h2 id="taskTitle" class="text-lg font-bold text-white mb-3">Tìm kiếm trong mảng xoay vòng</h2>
        
        <div class="text-slate-300 text-sm space-y-3 leading-relaxed border-t border-slate-700/80 pt-3">
          <div id="taskDesc" class="whitespace-pre-line">Đang tải...</div>
          
          <div class="bg-slate-900/80 rounded-lg p-3 border border-slate-700 text-xs">
            <p class="font-semibold text-slate-400 mb-1"><i class="fa-solid fa-arrow-right-to-bracket text-indigo-400 mr-1"></i> Định dạng Đầu vào:</p>
            <p id="taskInputFmt" class="font-mono text-slate-300"></p>
            <p class="font-semibold text-slate-400 mt-2 mb-1"><i class="fa-solid fa-arrow-right-from-bracket text-emerald-400 mr-1"></i> Định dạng Đầu ra:</p>
            <p id="taskOutputFmt" class="font-mono text-slate-300"></p>
            <p class="font-semibold text-slate-400 mt-2 mb-1"><i class="fa-solid fa-shield-halved text-amber-400 mr-1"></i> Ràng buộc Kỹ thuật:</p>
            <p id="taskConstraints" class="font-mono text-slate-300"></p>
          </div>
        </div>

        <!-- Edge Case Pedagogical Hints -->
        <div class="mt-4 border-t border-slate-700/80 pt-3">
          <h3 class="text-xs font-bold text-amber-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
            <i class="fa-solid fa-lightbulb"></i> Gợi ý Tư duy Kiểm thử Biên (Edge Cases)
          </h3>
          <ul id="edgeHintsList" class="space-y-1.5 text-xs text-slate-300 list-disc list-inside">
            <!-- Hints -->
          </ul>
        </div>
      </div>
    </div>

    <!-- RIGHT COLUMN: Code Editor, Edge Case Builder & Execution Console (7 cols) -->
    <div class="col-span-12 lg:col-span-7 flex flex-col gap-4 overflow-y-auto max-h-[calc(100vh-5.5rem)] pl-1">
      
      <!-- Editor Card -->
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4 shadow-sm flex flex-col">
        <div class="flex items-center justify-between mb-2">
          <div class="flex items-center space-x-2">
            <span class="text-xs font-bold text-slate-300 flex items-center gap-1.5">
              <i class="fa-brands fa-python text-amber-400 text-base"></i> Python 3.11 Web IDE
            </span>
            <span class="text-[11px] text-slate-400 bg-slate-700 px-2 py-0.5 rounded">Tự gõ: <span id="selfEditRatio">—</span></span>
            <span id="tracingStatusBadge" class="hidden text-[11px] bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 px-2 py-0.5 rounded font-bold">
              <i class="fa-solid fa-certificate"></i> Tracing Đạt
            </span>
          </div>
          <div class="flex items-center gap-3">
            <button onclick="triggerTracingModalManual()" class="text-xs text-indigo-400 hover:text-indigo-300 transition flex items-center gap-1">
              <i class="fa-solid fa-list-check"></i> Thử thách Tracing
            </button>
            <button onclick="resetBoilerplate()" class="text-xs text-slate-400 hover:text-slate-200 transition flex items-center gap-1">
              <i class="fa-solid fa-rotate-left"></i> Khôi phục mã mẫu
            </button>
          </div>
        </div>

        <textarea id="codeEditor"></textarea>

        <!-- Controls Button Bar -->
        <div class="mt-3 flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-700">
          <div class="flex items-center gap-2">
            <button onclick="runSandbox()" class="bg-slate-700 hover:bg-slate-600 text-slate-100 px-3.5 py-2 rounded-lg text-xs font-semibold transition flex items-center gap-2 border border-slate-600 shadow">
              <i class="fa-solid fa-flask text-indigo-400"></i> Chạy Thử Sandbox
            </button>
            <button onclick="runSandboxOnlyEdges()" class="bg-slate-700 hover:bg-slate-600 text-amber-300 px-3.5 py-2 rounded-lg text-xs font-semibold transition flex items-center gap-2 border border-amber-500/30 shadow">
              <i class="fa-solid fa-bolt text-amber-400"></i> Chạy Riêng Test Biên
            </button>
          </div>
          <button onclick="submitSolution()" class="bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white px-5 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 shadow-lg shadow-emerald-600/30">
            <i class="fa-solid fa-cloud-arrow-up"></i> Nộp Bài Đánh Giá Toàn Diện
          </button>
        </div>
      </div>

      <!-- CUSTOM EDGE TEST CASE BUILDER (Checklist 2 & 3 Focus) -->
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4 shadow-sm">
        <div class="flex items-center justify-between mb-3">
          <div class="flex items-center gap-2">
            <div class="w-7 h-7 rounded-lg bg-amber-500/20 text-amber-400 flex items-center justify-center font-bold text-sm">
              <i class="fa-solid fa-vial-circle-check"></i>
            </div>
            <div>
              <h3 class="text-xs font-bold text-white uppercase tracking-wider">Bộ Test Biên Tự Tạo (Custom Edge Tests)</h3>
              <p class="text-[11px] text-slate-400">Quy tắc sư phạm: Sinh viên cần tạo tối thiểu 2 test biên trước khi hoàn thành</p>
            </div>
          </div>
          <!-- Live Counter Badge -->
          <div id="edgeCountBadge" class="px-3 py-1 rounded-full text-xs font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30 flex items-center gap-1.5">
            <i class="fa-solid fa-triangle-exclamation"></i> Test Biên Đã Tạo: <span id="edgeCountNum">0</span>/2
          </div>
        </div>

        <!-- Add Edge Case Form -->
        <div class="bg-slate-900/90 rounded-lg p-3 border border-slate-700/80 mb-3 space-y-2">
          <div class="grid grid-cols-1 md:grid-cols-12 gap-2 text-xs">
            <div class="md:col-span-6">
              <label class="block text-slate-400 mb-1">Tham số đầu vào (JSON hoặc dạng list/dict):</label>
              <input type="text" id="edgeInput" placeholder='Ví dụ: {"nums": [], "target": 5} hoặc [[], 5]' class="w-full bg-slate-800 border border-slate-700 rounded px-2.5 py-1.5 text-slate-200 font-mono text-xs focus:outline-none focus:border-amber-500">
            </div>
            <div class="md:col-span-3">
              <label class="block text-slate-400 mb-1">Kết quả mong đợi (JSON):</label>
              <input type="text" id="edgeExpected" placeholder="Ví dụ: -1" class="w-full bg-slate-800 border border-slate-700 rounded px-2.5 py-1.5 text-slate-200 font-mono text-xs focus:outline-none focus:border-amber-500">
            </div>
            <div class="md:col-span-3">
              <label class="block text-slate-400 mb-1">Dạng biên / Mô tả:</label>
              <input type="text" id="edgeDesc" placeholder="Ví dụ: Mảng rỗng" class="w-full bg-slate-800 border border-slate-700 rounded px-2.5 py-1.5 text-slate-200 text-xs focus:outline-none focus:border-amber-500">
            </div>
          </div>
          <div class="flex justify-end pt-1">
            <button onclick="addCustomEdgeTest()" class="bg-amber-600 hover:bg-amber-500 text-white px-3 py-1.5 rounded text-xs font-bold transition flex items-center gap-1.5 shadow">
              <i class="fa-solid fa-plus"></i> Thêm Test Biên Này
            </button>
          </div>
        </div>

        <!-- Custom Edge Tests Table -->
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs border-collapse">
            <thead>
              <tr class="border-b border-slate-700 text-slate-400 text-[11px]">
                <th class="py-1.5 px-2">#</th>
                <th class="py-1.5 px-2">Đầu vào (Input)</th>
                <th class="py-1.5 px-2">Kết quả mong đợi</th>
                <th class="py-1.5 px-2">Đặc tính biên</th>
                <th class="py-1.5 px-2 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody id="edgeTestsTableBody">
              <tr>
                <td colspan="5" class="py-3 text-center text-slate-500 italic">Chưa có test case biên nào. Hãy nhấn thêm ở trên để đáp ứng chuẩn sư phạm!</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Execution Results Console -->
      <div id="resultsCard" class="bg-slate-800 border border-slate-700 rounded-xl p-4 shadow-sm hidden">
        <div class="flex items-center justify-between mb-2">
          <h3 class="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
            <i class="fa-solid fa-terminal text-indigo-400"></i> Kết Quả Thực Thi Sandbox & Đánh Giá
          </h3>
          <div id="metricsBadge" class="text-[11px] text-slate-400"></div>
        </div>
        
        <!-- Standard test results -->
        <div id="stdResultsBox" class="space-y-1.5 mb-3"></div>

        <!-- Edge test results -->
        <div id="edgeResultsBox" class="space-y-1.5"></div>
      </div>
    </div>
  </main>

  <!-- MODAL: KÍCH HOẠT QUY TẮC SƯ PHẠM RULE_MANDATORY_EDGE_CASE_TEST -->
  <div id="edgeRuleModal" class="fixed inset-0 bg-black/75 backdrop-blur-sm z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-slate-800 border-2 border-amber-500 rounded-2xl max-w-lg w-full p-6 shadow-2xl animate-bounce-short">
      <div class="flex items-start gap-4">
        <div class="w-12 h-12 rounded-xl bg-amber-500/20 text-amber-400 flex items-center justify-center text-2xl flex-shrink-0 border border-amber-500/40">
          <i class="fa-solid fa-triangle-exclamation"></i>
        </div>
        <div>
          <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40 uppercase">
            RULE_MANDATORY_EDGE_CASE_TEST • Mức độ MEDIUM
          </span>
          <h2 class="text-base font-bold text-white mt-1">Cảnh báo Sư phạm: Yêu cầu Bổ sung Test Biên!</h2>
          <p id="edgeModalMsg" class="text-xs text-slate-300 mt-2 leading-relaxed">
            Bài nộp của bạn đã vượt qua các test case mẫu có sẵn. Tuy nhiên, theo chuẩn năng lực <strong>PROG-COMP-AI-SPTH-2026</strong>, sinh viên Sư phạm Tin học cần tự tạo ít nhất <strong>02 test biên</strong> (mảng rỗng, giá trị âm, cực trị,...) để chứng minh tư duy bao quát bài toán và năng lực thiết kế bộ kiểm thử độc lập.
          </p>
        </div>
      </div>

      <div class="bg-slate-900/90 rounded-xl p-3 border border-slate-700 mt-4 text-xs">
        <p class="font-semibold text-amber-300 flex items-center gap-1.5 mb-1">
          <i class="fa-solid fa-check-double"></i> Yêu cầu hành động từ Hệ thống:
        </p>
        <p class="text-slate-300">
          Vui lòng thêm ít nhất <strong id="modalMissingCount" class="text-amber-400">2</strong> test case biên vào khung <em>"Bộ Test Biên Tự Tạo"</em> ở màn hình bên phải trước khi nộp bài được công nhận.
        </p>
      </div>

      <div class="mt-5 flex justify-end gap-3">
        <button onclick="closeEdgeModal()" class="bg-amber-600 hover:bg-amber-500 text-white px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-1.5 shadow-lg shadow-amber-600/30">
          <i class="fa-solid fa-pencil"></i> Đi Đến Tạo Test Biên Ngay
        </button>
      </div>
    </div>
  </div>

  <!-- MODAL: KÍCH HOẠT THỬ THÁCH CODE TRACING / MENTAL EXECUTION (Checklist 2 Focus) -->
  <div id="codeTracingModal" class="fixed inset-0 bg-black/80 backdrop-blur-md z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-slate-800 border-2 border-indigo-500 rounded-2xl max-w-2xl w-full p-6 shadow-2xl max-h-[90vh] flex flex-col">
      <div class="flex items-start justify-between border-b border-slate-700 pb-3 mb-3">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-indigo-500/20 text-indigo-400 flex items-center justify-center text-xl border border-indigo-500/30">
            <i class="fa-solid fa-microchip"></i>
          </div>
          <div>
            <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/40 uppercase">
              RULE_AI_DEPENDENCY_WARNING • Chống Lệ thuộc AI (>85%)
            </span>
            <h2 id="tracingModalTitle" class="text-base font-bold text-white mt-1">Thử thách Code Tracing (Mental Execution)</h2>
          </div>
        </div>
        <button onclick="closeTracingModal()" class="text-slate-400 hover:text-slate-200"><i class="fa-solid fa-xmark text-lg"></i></button>
      </div>

      <div class="text-xs text-slate-300 space-y-2 mb-3 bg-slate-900/80 p-3 rounded-xl border border-slate-700">
        <p id="tracingProblemContext" class="font-medium text-amber-300"></p>
        <p id="tracingDescription" class="text-slate-400"></p>
      </div>

      <!-- Questions Container -->
      <div id="tracingQuestionsContainer" class="flex-1 overflow-y-auto space-y-3 pr-1 text-xs">
        <!-- Rendered by JS -->
      </div>

      <!-- Feedback Area -->
      <div id="tracingFeedbackArea" class="mt-3 p-3 rounded-xl text-xs hidden"></div>

      <!-- Modal Footer -->
      <div class="mt-4 pt-3 border-t border-slate-700 flex items-center justify-between">
        <span class="text-[11px] text-slate-400">Đạt tối thiểu 75% để mở khóa nộp bài.</span>
        <div class="flex items-center gap-2">
          <button onclick="closeTracingModal()" class="bg-slate-700 hover:bg-slate-600 text-slate-300 px-3.5 py-1.5 rounded-lg text-xs font-medium transition">
            Đóng
          </button>
          <button onclick="submitTracingAnswers()" class="bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-1.5 rounded-lg text-xs font-bold transition flex items-center gap-1.5 shadow-lg shadow-indigo-600/30">
            <i class="fa-solid fa-check"></i> Xác nhận Lời giải Tracing
          </button>
        </div>
      </div>
    </div>
  </div>

  <!-- MODAL: AI ASSISTANT SOCRATIC PROMPT DRAWER -->
  <div id="aiAssistantModal" class="fixed inset-0 bg-black/75 backdrop-blur-sm z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-slate-800 border border-slate-700 rounded-2xl max-w-lg w-full p-5 shadow-2xl flex flex-col">
      <div class="flex items-center justify-between border-b border-slate-700 pb-2 mb-3">
        <h3 class="text-sm font-bold text-white flex items-center gap-2">
          <i class="fa-solid fa-robot text-indigo-400"></i> AI Trợ giảng Socratic & Kiểm thử Lệ thuộc AI
        </h3>
        <button onclick="closeAiAssistantModal()" class="text-slate-400 hover:text-slate-200"><i class="fa-solid fa-xmark"></i></button>
      </div>
      <div class="space-y-2 text-xs">
        <label class="text-slate-400">Nhập câu hỏi hoặc yêu cầu gửi AI:</label>
        <textarea id="aiPromptInput" rows="3" placeholder="Ví dụ: 'Gợi ý phân rã thuật toán' hoặc 'Cho xin code chuẩn tối ưu O(log n)'" class="w-full bg-slate-900 border border-slate-700 rounded-lg p-2.5 text-slate-200 focus:outline-none focus:border-indigo-500 font-sans text-xs"></textarea>
        <div class="flex flex-wrap gap-1.5 pt-1">
          <button onclick="setAiPromptPreset('Gợi ý tư duy Socratic')" class="px-2 py-1 rounded bg-slate-700 hover:bg-slate-600 text-[11px] text-slate-300">Gợi ý Socratic</button>
          <button onclick="setAiPromptPreset('Cho xin code giải sẵn hoàn chỉnh')" class="px-2 py-1 rounded bg-slate-700 hover:bg-slate-600 text-[11px] text-amber-300">Test xin code AI (Rule 1)</button>
        </div>
        <div class="flex justify-end pt-2">
          <button onclick="sendAiPrompt()" class="bg-indigo-600 hover:bg-indigo-500 text-white px-3.5 py-1.5 rounded-lg text-xs font-bold transition flex items-center gap-1.5">
            <i class="fa-solid fa-paper-plane"></i> Gửi Yêu Cầu
          </button>
        </div>
      </div>
      <!-- AI Response Box -->
      <div id="aiResponseCard" class="mt-3 p-3 bg-slate-900 rounded-lg border border-slate-700 text-xs hidden">
        <div class="flex items-center justify-between mb-1.5">
          <span class="font-bold text-indigo-300 flex items-center gap-1"><i class="fa-solid fa-brain"></i> Phản hồi AI Socratic:</span>
          <span id="aiTierBadge" class="text-[10px] text-slate-400"></span>
        </div>
        <div id="aiResponseText" class="text-slate-300 whitespace-pre-wrap font-mono leading-relaxed"></div>
      </div>
    </div>
  </div>

  <!-- TOAST: NON-INVASIVE AFFECTIVE SUPPORT BANNER (Checklist 3 Focus) -->
  <div id="affectAlertToast" class="fixed bottom-4 right-4 max-w-md w-full bg-slate-800/95 border border-amber-500/60 rounded-xl p-4 shadow-2xl backdrop-blur z-40 hidden animate-fade-in">
    <div class="flex items-start gap-3">
      <div class="w-8 h-8 rounded-lg bg-amber-500/20 text-amber-400 flex items-center justify-center text-sm flex-shrink-0 border border-amber-500/40">
        <i class="fa-solid fa-heart-pulse"></i>
      </div>
      <div class="flex-1">
        <div class="flex items-center justify-between">
          <span class="text-[10px] font-bold text-amber-400 uppercase tracking-wider">Hỗ trợ Cảm xúc Không Xâm lấn</span>
          <button onclick="dismissAffectToast()" class="text-slate-400 hover:text-slate-200 text-xs"><i class="fa-solid fa-xmark"></i></button>
        </div>
        <p id="affectToastMsg" class="text-xs text-slate-200 mt-1 leading-relaxed">
          Phát hiện bạn đang gặp khó khăn khi gỡ lỗi (> 2.5 phút). Đừng nản lòng!
        </p>
        <div class="mt-2.5 flex items-center gap-2">
          <button onclick="openAiAssistantModal(); dismissAffectToast();" class="px-2.5 py-1 rounded bg-amber-600 hover:bg-amber-500 text-white text-[11px] font-bold">
            Xem Gợi ý Tư duy Socratic
          </button>
          <button onclick="dismissAffectToast()" class="px-2.5 py-1 rounded bg-slate-700 hover:bg-slate-600 text-slate-300 text-[11px]">
            Tự suy nghĩ tiếp
          </button>
        </div>
      </div>
    </div>
  </div>

  <!-- MODAL: KẾT QUẢ ĐÁNH GIÁ RUBRIC & TỔNG THỂ -->
  <div id="rubricResultModal" class="fixed inset-0 bg-black/75 backdrop-blur-sm z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-slate-800 border border-slate-700 rounded-2xl max-w-xl w-full p-6 shadow-2xl">
      <div class="flex items-center justify-between border-b border-slate-700 pb-3 mb-4">
        <div>
          <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 uppercase">
            Kết quả Đánh giá Năng lực
          </span>
          <h2 class="text-base font-bold text-white mt-1">Báo cáo Đánh giá Theo Khung PROG-COMP-AI-SPTH-2026</h2>
        </div>
        <div id="modalTierBadge" class="px-3 py-1 rounded-full text-xs font-bold bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
          PROFICIENT
        </div>
      </div>

      <div class="grid grid-cols-2 gap-3 text-xs mb-4">
        <div class="bg-slate-900 p-2.5 rounded-lg border border-slate-700">
          <span class="text-slate-400">Test chuẩn vượt qua:</span>
          <p id="modalStdPassed" class="text-base font-bold text-emerald-400">4/4 (100%)</p>
        </div>
        <div class="bg-slate-900 p-2.5 rounded-lg border border-slate-700">
          <span class="text-slate-400">Test biên tự tạo:</span>
          <p id="modalEdgePassed" class="text-base font-bold text-amber-400">2/2</p>
        </div>
      </div>

      <!-- Domain Breakdown Table -->
      <div class="bg-slate-900 rounded-xl p-3 border border-slate-700 text-xs mb-4">
        <h4 class="font-bold text-slate-300 mb-2">Điểm Chi tiết 6 Miền Năng lực (Thang 1.0 - 4.0):</h4>
        <div id="domainScoresList" class="space-y-1.5">
          <!-- Scores rendered by JS -->
        </div>
      </div>

      <!-- Micro Check-in (Cảm xúc & Độ khó tự báo cáo) -->
      <div id="checkinCard" class="bg-slate-900/80 rounded-xl p-3 border border-indigo-500/30 text-xs mb-4 space-y-2.5">
        <div class="flex items-center justify-between">
          <span class="font-bold text-indigo-300"><i class="fa-solid fa-face-smile mr-1"></i> Cảm nhận nhanh của bạn sau lượt nộp này</span>
          <span id="checkinStatus" class="text-[11px] text-emerald-400"></span>
        </div>
        <div class="flex flex-wrap gap-1.5" id="checkinMoodBtns">
          <button type="button" onclick="setCheckinMood(4)" data-mood="4" class="chk-mood px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 hover:border-indigo-400">😄 Hứng thú</button>
          <button type="button" onclick="setCheckinMood(3)" data-mood="3" class="chk-mood px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 hover:border-indigo-400">🙂 Bình thường</button>
          <button type="button" onclick="setCheckinMood(2)" data-mood="2" class="chk-mood px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 hover:border-indigo-400">😕 Bối rối</button>
          <button type="button" onclick="setCheckinMood(1)" data-mood="1" class="chk-mood px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 hover:border-indigo-400">😩 Mệt / Nản</button>
        </div>
        <div class="flex flex-wrap items-center gap-1.5" id="checkinDiffBtns">
          <span class="text-slate-400 mr-1">Độ khó:</span>
          <button type="button" onclick="setCheckinDiff(1)" data-diff="1" class="chk-diff px-2 py-0.5 rounded bg-slate-800 border border-slate-700 hover:border-amber-400">Dễ</button>
          <button type="button" onclick="setCheckinDiff(2)" data-diff="2" class="chk-diff px-2 py-0.5 rounded bg-slate-800 border border-slate-700 hover:border-amber-400">Vừa sức</button>
          <button type="button" onclick="setCheckinDiff(3)" data-diff="3" class="chk-diff px-2 py-0.5 rounded bg-slate-800 border border-slate-700 hover:border-amber-400">Khó</button>
        </div>
        <div class="flex gap-2">
          <input id="checkinNote" type="text" maxlength="300" placeholder="Ghi chú ngắn chỗ bạn thấy khó (tùy chọn)..." class="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-2.5 py-1 text-slate-200 text-xs focus:outline-none focus:border-indigo-500">
          <button type="button" onclick="submitCheckin()" class="bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1 rounded-lg font-bold">Gửi</button>
        </div>
      </div>

      <div class="flex justify-end">
        <button onclick="closeRubricModal()" class="bg-slate-700 hover:bg-slate-600 text-white px-4 py-2 rounded-lg text-xs font-bold transition">
          Đóng
        </button>
      </div>
    </div>
  </div>

  <script>
/*__COMMON_JS__*/
    let editor;
    let currentTask = null;
    let customEdgeTests = [];
    let me = null;
    let adaptationEnabled = true;
    let taskOpenedAt = Date.now();
    let currentChallenge = null;
    let pendingEdit = null;

    // ---- Raw telemetry: edits are aggregated per origin and flushed every 2s; metrics are computed on the server.
    function flushPendingEdit() {
      if (pendingEdit && currentTask) {
        EventBuffer.push('edit', currentTask.id, pendingEdit);
      }
      pendingEdit = null;
    }
    setInterval(flushPendingEdit, 2000);

    async function flushTelemetry() {
      flushPendingEdit();
      await EventBuffer.flush();
    }

    window.onload = async function() {
      editor = CodeMirror.fromTextArea(document.getElementById('codeEditor'), {
        mode: 'python', theme: 'monokai', lineNumbers: true, indentUnit: 4, matchBrackets: true, autoCloseBrackets: true
      });

      editor.on('change', function(cm, change) {
        if (!currentTask) return;
        const origin = change.origin || 'unknown';   // '+input' | '+delete' | 'paste' | 'drop' | 'cut' | 'undo' | 'redo' | 'setValue' ...
        const inserted = change.text.join('\\n').length;
        const removed = (change.removed || []).join('\\n').length;
        if (pendingEdit && pendingEdit.origin !== origin) flushPendingEdit();
        if (!pendingEdit) pendingEdit = {origin: origin, inserted_chars: 0, removed_chars: 0, changes: 0};
        pendingEdit.inserted_chars += inserted;
        pendingEdit.removed_chars += removed;
        pendingEdit.changes += 1;
        if (origin === 'paste' || origin === 'drop' || origin === 'setValue') flushPendingEdit();
      });
      editor.getWrapperElement().addEventListener('paste', function(e) {
        const txt = (e.clipboardData && e.clipboardData.getData('text')) || '';
        if (currentTask) EventBuffer.push('paste', currentTask.id, {chars: txt.length});
      });
      window.addEventListener('focus', () => { if (currentTask) EventBuffer.push('focus', currentTask.id, {}); });
      window.addEventListener('blur', () => { if (currentTask) EventBuffer.push('blur', currentTask.id, {}); });

      const r = await api('/api/auth/me');
      me = await r.json();
      document.getElementById('studentName').textContent = me.full_name || me.username;
      document.getElementById('studentId').textContent = me.username;
      if (me.is_staff) document.getElementById('teacherLink').classList.remove('hidden');
      if (!me.is_staff) ensureConsent();

      setInterval(updateDebugTimer, 1000);
      setInterval(syncTelemetryWithServer, 15000);
      fetchTasks();
    };

    function updateDebugTimer() {
      const elapsedSec = Math.floor((Date.now() - taskOpenedAt) / 1000);
      const mins = String(Math.floor(elapsedSec / 60)).padStart(2, '0');
      const secs = String(elapsedSec % 60).padStart(2, '0');
      document.getElementById('hudDebugTimer').textContent = `${mins}:${secs}`;
    }

    function showRatio(ratio) {
      const txt = (ratio === null || ratio === undefined) ? '—' : Math.round(ratio * 100) + '%';
      document.getElementById('selfEditRatio').textContent = txt;
      const hud = document.getElementById('hudSelfEdit');
      hud.textContent = txt;
      hud.className = (ratio !== null && ratio !== undefined && ratio < 0.15) ? 'text-rose-400 font-mono font-bold' : 'text-emerald-400 font-mono';
    }

    function applyAdaptation(enabled) {
      adaptationEnabled = !!enabled;
      document.getElementById('aiAssistantBtn').classList.toggle('hidden', !adaptationEnabled);
      document.getElementById('telemetryHud').classList.toggle('xl:flex', adaptationEnabled);
    }

    async function syncTelemetryWithServer() {
      if (!currentTask) return;
      await flushTelemetry();
      try {
        const res = await api('/api/telemetry/analyze', {method: 'POST', body: {task_id: currentTask.id, current_code: editor ? editor.getValue() : ''}});
        if (!res.ok) return;
        const data = await res.json();
        applyAdaptation(data.adaptation_enabled);
        showRatio(data.student_self_edit_ratio);
        const aiSimPercent = Math.round((data.ai_prompt_copy_paste_similarity || 0) * 100);
        const hudAiSim = document.getElementById('hudAiSim');
        hudAiSim.textContent = aiSimPercent + '%';
        hudAiSim.className = aiSimPercent > 85 ? 'text-rose-400 font-mono font-bold animate-pulse' : 'text-slate-300 font-mono';
        updateAffectiveBadge(data.affective_state);
        if (data.affect_details && data.affect_details.should_intervene) showAffectToast(data.pedagogical_empathy_scaffold);
      } catch (e) { /* silent */ }
    }

    function updateAffectiveBadge(state) {
      const badge = document.getElementById('hudAffectBadge');
      const text = document.getElementById('hudAffectText');
      if (state === 'FRUSTRATED_STUCK') {
        badge.className = 'flex items-center gap-1.5 px-2.5 py-1 rounded bg-rose-500/20 text-rose-300 border border-rose-500/30 font-semibold';
        text.textContent = 'Nản chí (Frustrated)';
      } else if (state === 'CONFUSED_STRUGGLING') {
        badge.className = 'flex items-center gap-1.5 px-2.5 py-1 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 font-semibold';
        text.textContent = 'Bối rối (Confused)';
      } else {
        badge.className = 'flex items-center gap-1.5 px-2.5 py-1 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-semibold';
        text.textContent = 'Tập trung (Flow)';
      }
    }

    function showAffectToast(msg) {
      if (!adaptationEnabled) return;
      document.getElementById('affectToastMsg').textContent = msg;
      document.getElementById('affectAlertToast').classList.remove('hidden');
    }
    function dismissAffectToast() { document.getElementById('affectAlertToast').classList.add('hidden'); }

    async function fetchTasks() {
      try {
        const tasks = await (await api('/api/tasks')).json();
        const select = document.getElementById('taskSelect');
        select.innerHTML = '';
        tasks.forEach(t => {
          const opt = document.createElement('option');
          opt.value = t.id; opt.textContent = t.title;
          select.appendChild(opt);
        });
        if (tasks.length > 0) loadTask(tasks[0].id);
      } catch (e) { console.error(e); }
    }

    async function loadTask(taskId) {
      try {
        await flushTelemetry();
        const res = await api('/api/tasks/' + encodeURIComponent(taskId));
        currentTask = null;  // programmatic setValue below must not be attributed to the new task
        const task = await res.json();
        document.getElementById('taskTitle').textContent = task.title;
        document.getElementById('taskCategory').textContent = task.category;
        document.getElementById('taskDifficulty').textContent = task.difficulty;
        document.getElementById('taskDesc').textContent = task.description;
        document.getElementById('taskInputFmt').textContent = task.input_format;
        document.getElementById('taskOutputFmt').textContent = task.output_format;
        document.getElementById('taskConstraints').textContent = task.constraints;
        const hintsUl = document.getElementById('edgeHintsList');
        hintsUl.innerHTML = '';
        (task.edge_case_hints || []).forEach(h => { const li = document.createElement('li'); li.textContent = h; hintsUl.appendChild(li); });
        editor.setValue(task.boilerplate_code);
        currentTask = task;
        EventBuffer.push('task_open', task.id, {public_tests: task.public_tests_count, hidden_tests: task.hidden_tests_count});
        await flushTelemetry();
        customEdgeTests = [];
        renderEdgeTestsTable();
        taskOpenedAt = Date.now();
        document.getElementById('tracingStatusBadge').classList.add('hidden');
        showRatio(null);
        syncTelemetryWithServer();
      } catch (e) { console.error(e); }
    }

    function resetBoilerplate() {
      if (currentTask) editor.setValue(currentTask.boilerplate_code);   // origin 'setValue' -> not counted as typing
    }

    function addCustomEdgeTest() {
      const inVal = document.getElementById('edgeInput').value.trim();
      const expVal = document.getElementById('edgeExpected').value.trim();
      const descVal = document.getElementById('edgeDesc').value.trim();
      if (!inVal || !expVal) { alert('Vui lòng nhập cả tham số đầu vào và kết quả mong đợi!'); return; }
      let parsedIn, parsedExp;
      try { parsedIn = JSON.parse(inVal); } catch (e) { parsedIn = inVal; }
      try { parsedExp = JSON.parse(expVal); } catch (e) { parsedExp = expVal; }
      customEdgeTests.push({input_args: parsedIn, expected_output: parsedExp, edge_description: (descVal || 'Trường hợp biên tùy chỉnh').slice(0, 300)});
      if (currentTask) EventBuffer.push('edge_test_added', currentTask.id, {count: customEdgeTests.length});
      document.getElementById('edgeInput').value = '';
      document.getElementById('edgeExpected').value = '';
      document.getElementById('edgeDesc').value = '';
      renderEdgeTestsTable();
    }

    function removeEdgeTest(index) {
      customEdgeTests.splice(index, 1);
      if (currentTask) EventBuffer.push('edge_test_removed', currentTask.id, {count: customEdgeTests.length});
      renderEdgeTestsTable();
    }

    function renderEdgeTestsTable() {
      const tbody = document.getElementById('edgeTestsTableBody');
      const badge = document.getElementById('edgeCountBadge');
      const need = (currentTask && currentTask.min_custom_edge_tests) || 2;
      const n = customEdgeTests.length;
      if (n >= need) {
        badge.className = 'px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 flex items-center gap-1.5';
        badge.innerHTML = '<i class="fa-solid fa-circle-check"></i> Đã tạo: ' + esc(n) + '/' + esc(need) + ' test biên (máy chủ sẽ kiểm tra tính hợp lệ)';
      } else {
        badge.className = 'px-3 py-1 rounded-full text-xs font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30 flex items-center gap-1.5';
        badge.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i> Test Biên Đã Tạo: ' + esc(n) + '/' + esc(need);
      }
      if (n === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="py-3 text-center text-slate-500 italic">Chưa có test case biên nào. Hãy nhấn thêm ở trên để đáp ứng chuẩn sư phạm!</td></tr>';
        return;
      }
      tbody.innerHTML = '';
      customEdgeTests.forEach((t, idx) => {
        const tr = document.createElement('tr');
        tr.className = 'border-b border-slate-700/60 hover:bg-slate-700/30';
        tr.innerHTML = `
          <td class="py-2 px-2 text-slate-400 font-mono">${idx + 1}</td>
          <td class="py-2 px-2 text-slate-200 font-mono text-[11px] max-w-[140px] truncate">${esc(JSON.stringify(t.input_args))}</td>
          <td class="py-2 px-2 text-emerald-400 font-mono text-[11px] max-w-[80px] truncate">${esc(JSON.stringify(t.expected_output))}</td>
          <td class="py-2 px-2 text-amber-300 text-[11px]"><span class="bg-amber-500/10 px-1.5 py-0.5 rounded border border-amber-500/20">${esc(t.edge_description)}</span></td>
          <td class="py-2 px-2 text-right"><button class="text-rose-400 hover:text-rose-300 text-xs"><i class="fa-solid fa-trash"></i></button></td>`;
        tr.querySelector('button').onclick = () => removeEdgeTest(idx);
        tbody.appendChild(tr);
      });
    }

    async function runSandbox() {
      if (!currentTask) return;
      document.getElementById('resultsCard').classList.remove('hidden');
      await flushTelemetry();
      try {
        const res = await api('/api/sandbox/run-tests', {method: 'POST', body: {task_id: currentTask.id, code_snippet: editor.getValue(), custom_edge_tests: customEdgeTests}});
        const data = await res.json();
        if (!res.ok) { alert(typeof data.detail === 'string' ? data.detail : 'Dữ liệu không hợp lệ'); return; }
        renderResults(data);
      } catch (e) { alert('Lỗi kết nối Sandbox: ' + e); }
    }

    async function runSandboxOnlyEdges() {
      if (customEdgeTests.length === 0) { alert('Bạn chưa tạo test biên nào! Vui lòng thêm test biên trước.'); return; }
      runSandbox();
    }

    async function submitSolution() {
      if (!currentTask) return;
      await flushTelemetry();
      try {
        const res = await api('/api/sandbox/submit', {method: 'POST', body: {task_id: currentTask.id, code_snippet: editor.getValue(), custom_edge_tests: customEdgeTests}});
        const data = await res.json();
        if (!res.ok) { alert(typeof data.detail === 'string' ? data.detail : 'Dữ liệu không hợp lệ'); return; }
        renderResults(data.execution);
        showRatio(data.student_self_edit_ratio);
        if (data.status === 'code_tracing_required' && data.code_tracing_challenge) { openTracingModal(data.code_tracing_challenge); return; }
        if (data.is_edge_rule_triggered) {
          const edgeAlert = (data.pedagogical_rule_alerts || []).find(a => a.rule_id === 'RULE_MANDATORY_EDGE_CASE_TEST');
          document.getElementById('edgeModalMsg').textContent = edgeAlert ? edgeAlert.message : 'Yêu cầu tự thiết kế tối thiểu 2 test biên hợp lệ.';
          document.getElementById('modalMissingCount').textContent = edgeAlert ? edgeAlert.missing_count : 2;
          document.getElementById('edgeRuleModal').classList.remove('hidden');
          return;
        }
        openRubricModal(data);
      } catch (e) { alert('Lỗi nộp bài: ' + e); }
    }

    // CODE TRACING MODAL FUNCTIONS
    async function triggerTracingModalManual() {
      if (!currentTask) return;
      try {
        const res = await api('/api/code-tracing/challenge?task_id=' + encodeURIComponent(currentTask.id));
        const data = await res.json();
        if (!res.ok) { alert(typeof data.detail === 'string' ? data.detail : 'Chưa có thử thách'); return; }
        openTracingModal(data);
      } catch (e) { alert('Lỗi tải bài tập Code Tracing: ' + e); }
    }

    function openTracingModal(challenge) {
      currentChallenge = challenge;
      if (currentTask) EventBuffer.push('tracing_open', currentTask.id, {challenge_id: challenge.challenge_id});
      document.getElementById('tracingModalTitle').textContent = challenge.title || 'Thử thách Code Tracing (Mental Execution)';
      document.getElementById('tracingProblemContext').textContent = challenge.problem_context || '';
      document.getElementById('tracingDescription').textContent = challenge.description || '';
      const container = document.getElementById('tracingQuestionsContainer');
      container.innerHTML = '';
      (challenge.questions || []).forEach((q, idx) => {
        const div = document.createElement('div');
        div.className = 'bg-slate-900/90 p-3 rounded-xl border border-slate-700/80 space-y-2';
        div.innerHTML = `
          <p class="font-semibold text-slate-200"><span class="text-indigo-400 font-bold">Câu ${idx + 1}:</span> ${esc(q.prompt)}</p>
          <input type="text" placeholder="Nhập câu trả lời của bạn..." class="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-200 font-mono text-xs focus:outline-none focus:border-indigo-500">`;
        div.querySelector('input').dataset.qid = q.id;
        container.appendChild(div);
      });
      document.getElementById('tracingFeedbackArea').classList.add('hidden');
      document.getElementById('codeTracingModal').classList.remove('hidden');
    }

    function closeTracingModal() { document.getElementById('codeTracingModal').classList.add('hidden'); }

    async function submitTracingAnswers() {
      if (!currentChallenge || !currentTask) return;
      const answers = {};
      document.querySelectorAll('#tracingQuestionsContainer input').forEach(inp => { answers[inp.dataset.qid] = inp.value.trim(); });
      try {
        const res = await api('/api/code-tracing/verify', {method: 'POST', body: {task_id: currentTask.id, challenge_id: currentChallenge.challenge_id, answers: answers}});
        const result = await res.json();
        const fbArea = document.getElementById('tracingFeedbackArea');
        fbArea.classList.remove('hidden');
        if (!res.ok) {
          fbArea.className = 'mt-3 p-3 rounded-xl text-xs bg-rose-950/60 border border-rose-700 text-rose-200';
          fbArea.textContent = typeof result.detail === 'string' ? result.detail : 'Không thẩm định được.';
          return;
        }
        if (result.passed) {
          document.getElementById('tracingStatusBadge').classList.remove('hidden');
          fbArea.className = 'mt-3 p-3 rounded-xl text-xs bg-emerald-950/60 border border-emerald-700 text-emerald-200 space-y-2';
          fbArea.innerHTML = `<div class="font-bold flex items-center gap-1.5 text-emerald-300"><i class="fa-solid fa-circle-check text-base"></i> ${esc(result.message)}</div>
            <div class="text-[11px] text-emerald-400">Điểm: ${esc(result.score_percent)}% (${esc(result.correct_count)}/${esc(result.total_questions)} câu đúng)</div>`;
          setTimeout(() => { closeTracingModal(); alert('✓ Đã giải tỏa cảnh báo RULE_AI_DEPENDENCY_WARNING. Hãy nhấn "Nộp Bài Đánh Giá Toàn Diện" lại.'); }, 1800);
        } else {
          fbArea.className = 'mt-3 p-3 rounded-xl text-xs bg-rose-950/60 border border-rose-700 text-rose-200 space-y-2';
          const itemsHtml = (result.feedback_items || []).map(f => `<div class="border-t border-rose-800/60 pt-1 text-[11px]">
              <span class="${f.status === 'CORRECT' ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}">${f.status === 'CORRECT' ? '✓ Đúng' : '✗ Chưa chính xác'}:</span> ${esc(f.explanation || '')}</div>`).join('');
          fbArea.innerHTML = `<div class="font-bold flex items-center gap-1.5 text-rose-300"><i class="fa-solid fa-circle-xmark text-base"></i> ${esc(result.message)}</div>
            <div class="text-[11px]">Điểm: ${esc(result.score_percent)}% (${esc(result.correct_count)}/${esc(result.total_questions)} câu)</div>${itemsHtml}
            <button class="mt-2 bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1 rounded" id="newChallengeBtn">Nhận thử thách mới</button>`;
          document.getElementById('newChallengeBtn').onclick = triggerTracingModalManual;
        }
      } catch (e) { alert('Lỗi thẩm định Tracing: ' + e); }
    }

    // AI ASSISTANT MODAL FUNCTIONS
    function openAiAssistantModal() {
      if (!adaptationEnabled) return;
      if (currentTask) EventBuffer.push('assistant_open', currentTask.id, {});
      document.getElementById('aiAssistantModal').classList.remove('hidden');
      document.getElementById('aiPromptInput').focus();
    }
    function closeAiAssistantModal() { document.getElementById('aiAssistantModal').classList.add('hidden'); }
    function setAiPromptPreset(text) { document.getElementById('aiPromptInput').value = text; }

    async function sendAiPrompt() {
      const prompt = document.getElementById('aiPromptInput').value.trim();
      if (!prompt || !currentTask) return;
      try {
        const res = await api('/api/ai-assistant/prompt', {method: 'POST', body: {
          task_id: currentTask.id, prompt_text: prompt, current_code: editor.getValue(),
          request_type: /code|mã|đáp án|giải hộ/i.test(prompt) ? 'request_code' : 'ask_hint'}});
        const data = await res.json();
        document.getElementById('aiResponseCard').classList.remove('hidden');
        document.getElementById('aiResponseText').textContent = res.ok ? data.message : (typeof data.detail === 'string' ? data.detail : 'Lỗi');
        document.getElementById('aiTierBadge').textContent = data.scaffolding_tier ? ('Bậc: ' + data.scaffolding_tier) : '';
        if (data.enabled === false) applyAdaptation(false);
      } catch (e) { alert('Lỗi kết nối AI: ' + e); }
    }

    function testLabel(r) { return r.hidden ? ('Test ẩn #' + esc(r.test_index)) : ('Test #' + esc(r.test_index) + ': In: <code class="text-slate-300 font-mono">' + esc(JSON.stringify(r.input_args)) + '</code> ➔ Exp: <code class="text-slate-300 font-mono">' + esc(JSON.stringify(r.expected_output)) + '</code>'); }

    function renderResults(data) {
      data = data || {};
      document.getElementById('resultsCard').classList.remove('hidden');
      document.getElementById('metricsBadge').textContent = `Thời gian chạy test: ${data.execution_time_ms || 0}ms`;
      const stdBox = document.getElementById('stdResultsBox');
      stdBox.innerHTML = '<div class="text-[11px] font-bold text-slate-400 mb-1">Bộ Test Case Chuẩn (công khai + ẩn):</div>';
      if (!data.success && data.message) {
        const div = document.createElement('div');
        div.className = 'p-2 rounded text-xs bg-rose-950/40 border border-rose-800/60 text-rose-200 whitespace-pre-wrap';
        div.textContent = data.message;
        stdBox.appendChild(div);
      }
      (data.standard_results || []).forEach(r => {
        const div = document.createElement('div');
        div.className = `p-2 rounded text-xs flex items-center justify-between border ${r.passed ? 'bg-emerald-950/40 border-emerald-800/60 text-emerald-200' : 'bg-rose-950/40 border-rose-800/60 text-rose-200'}`;
        div.innerHTML = `<span>${testLabel(r)}${r.error_message ? ' <span class="text-rose-300">' + esc(r.error_message) + '</span>' : ''}</span>
          <span class="font-bold font-mono">${r.passed ? '✓ PASSED' : '✗ FAILED'} (${esc(r.execution_time_ms)}ms)</span>`;
        stdBox.appendChild(div);
      });
      const edgeBox = document.getElementById('edgeResultsBox');
      edgeBox.innerHTML = '<div class="text-[11px] font-bold text-amber-400 mb-1 mt-2">Bộ Test Biên Tự Tạo (đối chiếu với lời giải mẫu ở máy chủ):</div>';
      if ((data.edge_results || []).length === 0) {
        edgeBox.innerHTML += '<div class="text-xs text-slate-500 italic p-2 bg-slate-900 rounded">Chưa có kết quả test biên nào.</div>';
        return;
      }
      data.edge_results.forEach(r => {
        const notes = [];
        if (r.input_valid === false) notes.push('đầu vào không hợp lệ theo ràng buộc');
        if (r.expected_verified === false) notes.push('kết quả mong đợi bạn khai báo chưa đúng');
        if (r.duplicate) notes.push('trùng test biên khác');
        if (r.same_as_public_test) notes.push('trùng test mẫu của đề');
        const div = document.createElement('div');
        div.className = `p-2 rounded text-xs flex items-center justify-between border ${r.passed && r.counted ? 'bg-emerald-950/40 border-emerald-800/60 text-emerald-200' : 'bg-rose-950/40 border-rose-800/60 text-rose-200'}`;
        div.innerHTML = `<span>[Edge] #${esc(r.test_index)} (${esc(r.edge_description)}): In: <code class="text-slate-300 font-mono">${esc(JSON.stringify(r.input_args))}</code> ➔ Exp: <code class="text-slate-300 font-mono">${esc(JSON.stringify(r.expected_output))}</code>
          ${notes.length ? '<br><span class="text-amber-300">Không được tính: ' + esc(notes.join('; ')) + '</span>' : ''}</span>
          <span class="font-bold font-mono">${r.passed ? '✓ PASSED' : '✗ FAILED'} (${esc(r.execution_time_ms)}ms)</span>`;
        edgeBox.appendChild(div);
      });
    }

    function closeEdgeModal() {
      document.getElementById('edgeRuleModal').classList.add('hidden');
      document.getElementById('edgeInput').focus();
    }

    let lastSubmissionId = null;
    let selectedMood = null;
    let selectedDiff = null;

    function setCheckinMood(m) {
      selectedMood = m;
      document.querySelectorAll('.chk-mood').forEach(b => {
        const active = parseInt(b.dataset.mood, 10) === m;
        b.className = 'chk-mood px-2.5 py-1 rounded-lg border text-xs ' + (active ? 'bg-indigo-600 border-indigo-400 text-white font-bold' : 'bg-slate-800 border-slate-700 text-slate-200 hover:border-indigo-400');
      });
    }
    function setCheckinDiff(d) {
      selectedDiff = d;
      document.querySelectorAll('.chk-diff').forEach(b => {
        const active = parseInt(b.dataset.diff, 10) === d;
        b.className = 'chk-diff px-2 py-0.5 rounded border text-xs ' + (active ? 'bg-amber-600 border-amber-400 text-white font-bold' : 'bg-slate-800 border-slate-700 text-slate-200 hover:border-amber-400');
      });
    }
    async function submitCheckin() {
      if (!currentTask || !selectedMood) {
        document.getElementById('checkinStatus').textContent = 'Hãy chọn cảm xúc trước khi gửi.';
        return;
      }
      const r = await api('/api/student/checkin', {
        method: 'POST',
        body: {
          task_id: currentTask.id,
          submission_id: lastSubmissionId,
          mood: selectedMood,
          perceived_difficulty: selectedDiff,
          note: document.getElementById('checkinNote').value.trim(),
        }
      });
      const d = await r.json();
      document.getElementById('checkinStatus').textContent = r.ok
        ? ('✓ Đã lưu (' + d.mood_emoji + ' ' + d.mood_label + ')')
        : (typeof d.detail === 'string' ? d.detail : 'Không lưu được');
    }

    function openRubricModal(data) {
      lastSubmissionId = data.submission_id || null;
      selectedMood = null; selectedDiff = null;
      document.getElementById('checkinNote').value = '';
      document.getElementById('checkinStatus').textContent = '';
      document.querySelectorAll('.chk-mood').forEach(b => b.className = 'chk-mood px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-slate-200 hover:border-indigo-400');
      document.querySelectorAll('.chk-diff').forEach(b => b.className = 'chk-diff px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-200 hover:border-amber-400');
      const modal = document.getElementById('rubricResultModal');
      const assessment = data.rubric_assessment || {};
      const scores = assessment.domain_scores || {};
      const labels = assessment.domain_labels || {};
      const ex = data.execution || {};
      document.getElementById('modalTierBadge').textContent = assessment.overall_tier || '';
      document.getElementById('modalStdPassed').textContent = `${ex.standard_tests_passed || 0}/${ex.standard_tests_total || 0} (${Math.round((ex.test_cases_passed_ratio || 0) * 100)}%)`;
      document.getElementById('modalEdgePassed').textContent = `${ex.edge_tests_passed || 0}/${ex.edge_tests_total || 0} hợp lệ`;
      const list = document.getElementById('domainScoresList');
      list.innerHTML = '';
      for (const k of Object.keys(scores)) {
        const val = scores[k];
        const row = document.createElement('div');
        row.className = 'flex items-center justify-between text-xs py-1 border-b border-slate-800';
        row.innerHTML = `<span class="text-slate-300">${esc(k)}: ${esc(labels[k] || '')}</span>
          <span class="font-mono font-bold ${val >= 3.0 ? 'text-emerald-400' : (val >= 2.0 ? 'text-amber-400' : 'text-rose-400')}">${esc(val)} / 4.0</span>`;
        list.appendChild(row);
      }
      const note = document.createElement('div');
      note.className = 'text-[10px] text-slate-500 pt-1';
      note.textContent = 'Điểm tự động (' + (assessment.scoring_method || 'heuristic') + '), chờ giảng viên thẩm định.';
      list.appendChild(note);
      modal.classList.remove('hidden');
    }

    function closeRubricModal() { document.getElementById('rubricResultModal').classList.add('hidden'); }
  </script>
</body>
</html>
"""

TEACHER_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Cổng Giảng viên & Giám sát HITL | Đề tài NCS Nguyễn Trọng Nhân</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
</head>
<body class="bg-slate-900 text-slate-100 min-h-screen flex flex-col font-sans">
  <header class="bg-slate-800 border-b border-slate-700 px-6 py-3 flex items-center justify-between">
    <div class="flex items-center space-x-3">
      <div class="w-9 h-9 rounded-lg bg-amber-500/20 text-amber-400 flex items-center justify-center font-bold text-lg border border-amber-500/30">
        <i class="fa-solid fa-chalkboard-user"></i>
      </div>
      <div>
        <h1 class="text-sm font-bold text-white">Cổng Giảng viên Sư phạm & Giám sát HITL (Human-in-the-Loop)</h1>
        <p class="text-xs text-slate-400">Đánh giá Năng lực Lập trình trong Bối cảnh AI • <span id="whoami"></span></p>
      </div>
    </div>
    <div class="flex items-center gap-3">
      <a href="/api/teacher/export-spss" class="bg-emerald-600 hover:bg-emerald-500 text-white px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center gap-1.5 shadow">
        <i class="fa-solid fa-file-csv"></i> Xuất Dữ liệu SPSS/SmartPLS (.csv)
      </a>
      <a href="/api/teacher/export-checkins.csv" class="bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center gap-1.5 shadow">
        <i class="fa-solid fa-face-smile"></i> Xuất Check-in (.csv)
      </a>
      <a href="/api/teacher/export-spss/codebook.csv" class="bg-slate-700 hover:bg-slate-600 text-slate-200 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-600">Codebook</a>
      <a href="/" class="bg-slate-700 hover:bg-slate-600 text-slate-200 px-3 py-1.5 rounded-lg text-xs font-medium transition flex items-center gap-1.5 border border-slate-600">
        <i class="fa-solid fa-code"></i> Web IDE
      </a>
      <button onclick="logout()" class="bg-rose-600/30 hover:bg-rose-600/50 text-rose-200 px-3 py-1.5 rounded-lg text-xs font-semibold border border-rose-500/40">
        <i class="fa-solid fa-right-from-bracket"></i> Đăng xuất
      </button>
    </div>
  </header>

  <main class="flex-1 p-6 space-y-6 max-w-7xl mx-auto w-full">
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4"><span class="text-xs text-slate-400">Tổng lượt nộp bài</span><p id="statTotalSubs" class="text-2xl font-bold text-white mt-1">0</p></div>
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4"><span class="text-xs text-slate-400">Nhắc bổ sung Test Biên</span><p id="statEdgeAlerts" class="text-2xl font-bold text-amber-400 mt-1">0</p></div>
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4"><span class="text-xs text-slate-400">Cảnh báo Lệ thuộc AI</span><p id="statAiDepAlerts" class="text-2xl font-bold text-rose-400 mt-1">0</p></div>
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4"><span class="text-xs text-slate-400">Code Tracing Đạt</span><p id="statTracingCompleted" class="text-2xl font-bold text-emerald-400 mt-1">0</p></div>
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4"><span class="text-xs text-slate-400">Tương đồng AI bình quân</span><p id="statAvgAiSim" class="text-2xl font-bold text-indigo-400 mt-1">0%</p></div>
    </div>

    <!-- HITL review queue -->
    <div class="bg-slate-800 border border-slate-700 rounded-xl p-5 shadow-sm">
      <h2 class="text-sm font-bold text-white mb-3 flex items-center gap-2"><i class="fa-solid fa-user-check text-amber-400"></i> Hàng chờ Thẩm định Rubric (HITL)</h2>
      <div class="flex flex-wrap gap-2 text-xs mb-3">
        <select id="fCourse" class="bg-slate-900 border border-slate-700 rounded px-2 py-1"><option value="">Mọi học phần</option></select>
        <select id="fGroup" class="bg-slate-900 border border-slate-700 rounded px-2 py-1"><option value="">Mọi nhóm</option><option value="EXPERIMENTAL">Thực nghiệm (TN)</option><option value="CONTROL">Đối chứng (ĐC)</option></select>
        <select id="fTask" class="bg-slate-900 border border-slate-700 rounded px-2 py-1"><option value="">Mọi bài toán</option></select>
        <select id="fFlag" class="bg-slate-900 border border-slate-700 rounded px-2 py-1">
          <option value="">Mọi cờ</option><option value="ai_dependency">Phụ thuộc AI</option><option value="edge">Thiếu test biên</option>
          <option value="scaffolding">Bế tắc (giàn giáo)</option><option value="error">Lỗi chạy</option></select>
        <select id="fRole" class="bg-slate-900 border border-slate-700 rounded px-2 py-1"><option value="primary">Chờ người chấm chính</option><option value="secondary">Chờ người chấm độc lập</option><option value="">Tất cả bài nộp</option></select>
        <button onclick="loadQueue()" class="bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1 rounded font-bold">Lọc</button>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs border-collapse">
          <thead><tr class="border-b border-slate-700 text-slate-400 text-[11px]">
            <th class="py-2 px-2">Mã SV</th><th class="py-2 px-2">Họ tên</th><th class="py-2 px-2">Nhóm</th><th class="py-2 px-2">Bài toán</th>
            <th class="py-2 px-2">Lần</th><th class="py-2 px-2">Trạng thái</th><th class="py-2 px-2">Cờ</th><th class="py-2 px-2">AI D1–D6</th>
            <th class="py-2 px-2">Đã chấm</th><th class="py-2 px-2"></th></tr></thead>
          <tbody id="queueBody"></tbody>
        </table>
      </div>
    </div>

    <!-- Agreement -->
    <div class="bg-slate-800 border border-slate-700 rounded-xl p-5 shadow-sm">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-sm font-bold text-white flex items-center gap-2"><i class="fa-solid fa-scale-balanced text-indigo-400"></i> Độ tin cậy giữa người chấm (Inter-rater)</h2>
        <button onclick="loadAgreement()" class="text-xs bg-slate-700 hover:bg-slate-600 px-3 py-1 rounded">Tính lại</button>
      </div>
      <div id="agreementBox" class="text-xs text-slate-300"></div>
    </div>

    <!-- Student Care Board (Sổ Quan tâm & Can thiệp sớm) -->
    <div class="bg-slate-800 border border-slate-700 rounded-xl p-5 shadow-sm">
      <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
        <h2 class="text-sm font-bold text-white flex items-center gap-2">
          <i class="fa-solid fa-heart-circle-exclamation text-rose-400"></i> Sổ Quan tâm Sinh viên (Care Board)
        </h2>
        <div class="flex items-center gap-2 text-[11px]" id="careSummaryBadges"></div>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs border-collapse">
          <thead><tr class="border-b border-slate-700 text-slate-400 text-[11px]">
            <th class="py-2 px-2">Sinh viên</th><th class="py-2 px-2">Mức ưu tiên</th><th class="py-2 px-2">Lý do &amp; Tín hiệu</th>
            <th class="py-2 px-2">Check-in gần nhất</th><th class="py-2 px-2">Gợi ý can thiệp</th><th class="py-2 px-2">Hỗ trợ gần nhất</th><th class="py-2 px-2"></th>
          </tr></thead>
          <tbody id="careBoardBody"></tbody>
        </table>
      </div>
      <div id="careNoteBox" class="hidden mt-4 p-3 rounded-xl bg-slate-900 border border-indigo-500/40 text-xs space-y-2">
        <div class="flex items-center justify-between">
          <span class="font-bold text-indigo-300">Ghi nhận hỗ trợ cho: <span id="careTargetName" class="text-white"></span></span>
          <button onclick="document.getElementById('careNoteBox').classList.add('hidden')" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark"></i></button>
        </div>
        <div class="flex flex-wrap gap-2">
          <select id="careKind" class="bg-slate-800 border border-slate-700 rounded px-2 py-1"></select>
          <input id="careNoteText" type="text" maxlength="500" placeholder="Nội dung đã trao đổi / hỗ trợ sinh viên..." class="flex-1 min-w-[220px] bg-slate-800 border border-slate-700 rounded px-2.5 py-1 text-slate-200">
          <button onclick="submitCareNote()" class="bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1 rounded font-bold">Lưu sổ quan tâm</button>
        </div>
        <span id="careMsg" class="text-[11px] text-emerald-400"></span>
      </div>
    </div>

    <!-- Recent submissions -->
    <div class="bg-slate-800 border border-slate-700 rounded-xl p-5 shadow-sm">
      <h2 class="text-sm font-bold text-white mb-3 flex items-center gap-2"><i class="fa-solid fa-clock-rotate-left text-indigo-400"></i> Nhật ký Nộp bài, Telemetry (máy chủ) & Cảm xúc</h2>
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs border-collapse">
          <thead><tr class="border-b border-slate-700 text-slate-400 text-[11px]">
            <th class="py-2 px-3">Mã SV</th><th class="py-2 px-3">Họ và Tên</th><th class="py-2 px-3">Nhóm</th><th class="py-2 px-3">Bài toán</th>
            <th class="py-2 px-3">Test chuẩn</th><th class="py-2 px-3">Test Biên</th><th class="py-2 px-3">AI Sim</th><th class="py-2 px-3">Tự gõ</th>
            <th class="py-2 px-3">Code Tracing</th><th class="py-2 px-3">Cảm xúc</th><th class="py-2 px-3">Rubric</th><th class="py-2 px-3">Thời gian</th><th class="py-2 px-3">PDF</th></tr></thead>
          <tbody id="subsTableBody"></tbody>
        </table>
      </div>
    </div>

    <!-- Accounts -->
    <div class="bg-slate-800 border border-slate-700 rounded-xl p-5 shadow-sm text-xs">
      <h2 class="text-sm font-bold text-white mb-3 flex items-center gap-2"><i class="fa-solid fa-users text-emerald-400"></i> Tài khoản sinh viên</h2>
      <div class="grid md:grid-cols-2 gap-4">
        <div class="space-y-2">
          <input id="newUser" placeholder="Mã sinh viên (tên đăng nhập)" class="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1.5">
          <input id="newName" placeholder="Họ và tên" class="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1.5">
          <button onclick="createStudent()" class="bg-emerald-600 hover:bg-emerald-500 text-white px-3 py-1.5 rounded font-bold">Tạo tài khoản</button>
        </div>
        <div class="space-y-2">
          <textarea id="csvImport" rows="4" placeholder="username,full_name (mỗi dòng một sinh viên)" class="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1.5 font-mono"></textarea>
          <button onclick="importStudents()" class="bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1.5 rounded font-bold">Nhập CSV</button>
        </div>
      </div>
      <p class="text-slate-400 mt-2">Mật khẩu tạm thời chỉ hiển thị MỘT lần dưới đây – hãy chuyển cho sinh viên qua kênh an toàn.</p>
      <pre id="accountResult" class="mt-2 bg-slate-950 rounded p-2 text-emerald-300 whitespace-pre-wrap"></pre>
    </div>
  </main>

  <!-- Detail + review modal -->
  <div id="detailModal" class="fixed inset-0 bg-black/80 z-50 hidden flex items-start justify-center p-4 overflow-y-auto">
    <div class="bg-slate-800 border border-slate-600 rounded-2xl max-w-5xl w-full p-5 my-6 text-xs">
      <div class="flex items-center justify-between border-b border-slate-700 pb-2 mb-3">
        <h3 id="dTitle" class="text-sm font-bold text-white"></h3>
        <button onclick="closeDetail()" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark"></i></button>
      </div>
      <div id="dBody" class="space-y-3"></div>
      <div class="mt-4 border-t border-slate-700 pt-3">
        <h4 class="font-bold text-amber-300 mb-2">Phiếu thẩm định của giảng viên (điểm AI được giữ nguyên)</h4>
        <div class="flex flex-wrap gap-2 items-center mb-2">
          <label>Vai trò: <select id="rRole" class="bg-slate-900 border border-slate-700 rounded px-2 py-1"><option value="primary">Người chấm chính</option><option value="secondary">Người chấm độc lập</option></select></label>
          <label>Quyết định: <select id="rDecision" class="bg-slate-900 border border-slate-700 rounded px-2 py-1"><option value="accept">Chấp nhận điểm AI</option><option value="adjust">Điều chỉnh điểm</option><option value="reject">Bác bỏ đánh giá AI</option></select></label>
        </div>
        <div id="rScores" class="grid grid-cols-6 gap-2 mb-2"></div>
        <textarea id="rReason" rows="3" placeholder="Nhận xét / lý do (bắt buộc khi điều chỉnh hoặc bác bỏ)" class="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1.5"></textarea>
        <div class="flex justify-between items-center mt-2">
          <span id="rMsg" class="text-amber-300"></span>
          <button onclick="submitReview()" class="bg-amber-600 hover:bg-amber-500 text-white px-4 py-1.5 rounded font-bold">Lưu thẩm định</button>
        </div>
      </div>
    </div>
  </div>

  <script>
/*__COMMON_JS__*/
    const DOMAINS = ['D1','D2','D3','D4','D5','D6'];
    let currentDetail = null;
    function pct(v){ return (v === null || v === undefined) ? '—' : Math.round(v * 100) + '%'; }
    function groupLabel(g){ return g === 'CONTROL' ? 'ĐC' : (g === 'EXPERIMENTAL' ? 'TN' : '—'); }

    async function init(){
      const me = await (await api('/api/auth/me')).json();
      document.getElementById('whoami').textContent = (me.full_name || me.username) + ' (' + me.role + ')';
      try {
        const courses = await (await api('/api/study/courses')).json();
        const sel = document.getElementById('fCourse');
        courses.forEach(c => { const o = document.createElement('option'); o.value = c.id; o.textContent = c.code + ' – ' + c.name; sel.appendChild(o); });
      } catch(e) {}
      const tasks = await (await api('/api/tasks')).json();
      const ts = document.getElementById('fTask');
      tasks.forEach(t => { const o = document.createElement('option'); o.value = t.id; o.textContent = t.title; ts.appendChild(o); });
      loadStats(); loadQueue(); loadAgreement(); loadCareBoard();
    }

    let careTargetStudentId = null;
    async function loadCareBoard() {
      const d = await (await api('/api/teacher/care-board')).json();
      const sum = d.summary || {};
      document.getElementById('careSummaryBadges').innerHTML = `
        <span class="px-2 py-0.5 rounded bg-rose-500/20 text-rose-300 font-bold">Cần quan tâm ngay: ${esc(sum.red || 0)}</span>
        <span class="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-bold">Theo dõi: ${esc(sum.amber || 0)}</span>
        <span class="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-bold">Ổn định: ${esc(sum.green || 0)}</span>
        <span class="px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300">Đã hỗ trợ (7 ngày): ${esc(sum.cared || 0)}/${esc(sum.total || 0)}</span>`;
      const sel = document.getElementById('careKind');
      sel.innerHTML = '';
      Object.entries(d.care_kinds || {}).forEach(([k, v]) => {
        const o = document.createElement('option'); o.value = k; o.textContent = v; sel.appendChild(o);
      });
      const tbody = document.getElementById('careBoardBody');
      tbody.innerHTML = '';
      if (!d.rows || !d.rows.length) {
        tbody.innerHTML = '<tr><td colspan="7" class="text-center py-4 text-slate-500 italic">Chưa có sinh viên nào.</td></tr>';
        return;
      }
      d.rows.forEach(r => {
        const badge = r.level === 'red' ? 'bg-rose-500/20 text-rose-300' : (r.level === 'amber' ? 'bg-amber-500/20 text-amber-300' : 'bg-emerald-500/20 text-emerald-300');
        const whyHtml = (r.why && r.why.length) ? r.why.map(w => '<div>• ' + esc(w) + '</div>').join('') : '<span class="text-slate-500">Không có cảnh báo</span>';
        const chkHtml = r.latest_checkin ? (esc(r.latest_checkin.mood_emoji) + ' ' + esc(r.latest_checkin.mood_label) + (r.latest_checkin.difficulty_label ? ' (' + esc(r.latest_checkin.difficulty_label) + ')' : '')) : '—';
        const noteHtml = r.latest_note ? ('<div><b>' + esc(r.latest_note.kind_label) + '</b></div><div class="text-slate-400">' + esc(r.latest_note.note) + '</div>') : '—';
        const tr = document.createElement('tr');
        tr.className = 'border-b border-slate-700/60 hover:bg-slate-700/30 align-top';
        tr.innerHTML = `
          <td class="py-2 px-2"><div class="font-medium text-white">${esc(r.full_name)}</div><div class="text-[10px] text-slate-400">${esc(r.username)}</div></td>
          <td class="py-2 px-2"><span class="px-2 py-0.5 rounded text-[10px] font-bold ${badge}">${esc(r.level_label)}</span><div class="text-[10px] text-slate-400 mt-0.5">${esc(r.points)} đ</div></td>
          <td class="py-2 px-2 text-[11px] text-slate-300">${whyHtml}</td>
          <td class="py-2 px-2 text-[11px]">${chkHtml}</td>
          <td class="py-2 px-2 text-[11px] text-indigo-300 max-w-[220px]">${esc(r.tip)}</td>
          <td class="py-2 px-2 text-[11px]">${noteHtml}</td>
          <td class="py-2 px-2"><button class="bg-indigo-600 hover:bg-indigo-500 text-white px-2 py-1 rounded text-[11px] font-bold care-open-btn">Ghi nhận</button></td>`;
        tr.querySelector('.care-open-btn').onclick = () => openCareNoteBox(r.student_id, r.full_name);
        tbody.appendChild(tr);
      });
    }
    function openCareNoteBox(studentId, fullName) {
      careTargetStudentId = studentId;
      document.getElementById('careTargetName').textContent = fullName;
      document.getElementById('careNoteText').value = '';
      document.getElementById('careMsg').textContent = '';
      document.getElementById('careNoteBox').classList.remove('hidden');
    }
    async function submitCareNote() {
      if (!careTargetStudentId) return;
      const r = await api('/api/teacher/care-notes', {
        method: 'POST',
        body: { student_id: careTargetStudentId, kind: document.getElementById('careKind').value, note: document.getElementById('careNoteText').value.trim() }
      });
      const d = await r.json();
      document.getElementById('careMsg').textContent = r.ok ? '✓ Đã lưu vào sổ quan tâm.' : (typeof d.detail === 'string' ? d.detail : 'Dữ liệu không hợp lệ');
      if (r.ok) loadCareBoard();
    }

    async function loadStats() {
      const data = await (await api('/api/teacher/summary')).json();
      document.getElementById('statTotalSubs').textContent = data.total_submissions;
      document.getElementById('statEdgeAlerts').textContent = data.edge_rule_triggers_count;
      document.getElementById('statAiDepAlerts').textContent = data.ai_dependency_alerts_count || 0;
      document.getElementById('statTracingCompleted').textContent = data.code_tracing_passed_count || 0;
      document.getElementById('statAvgAiSim').textContent = (data.average_ai_similarity_percent || 0) + '%';
      const tbody = document.getElementById('subsTableBody');
      tbody.innerHTML = '';
      if (!data.recent_submissions.length) { tbody.innerHTML = '<tr><td colspan="13" class="text-center py-4 text-slate-500 italic">Chưa có lượt nộp bài nào.</td></tr>'; return; }
      data.recent_submissions.forEach(s => {
        const tr = document.createElement('tr');
        tr.className = 'border-b border-slate-700/60 hover:bg-slate-700/30';
        const affect = s.affective_state === 'FRUSTRATED_STUCK' ? '<span class="px-2 py-0.5 rounded text-[10px] bg-rose-500/20 text-rose-300 font-bold">Nản chí</span>'
          : (s.affective_state === 'CONFUSED_STRUGGLING' ? '<span class="px-2 py-0.5 rounded text-[10px] bg-amber-500/20 text-amber-300 font-bold">Bối rối</span>'
          : '<span class="px-2 py-0.5 rounded text-[10px] bg-emerald-500/20 text-emerald-300 font-bold">Flow</span>');
        const selfEdit = s.student_self_edit_ratio === null ? '—' : esc(s.student_self_edit_ratio) + '%';
        tr.innerHTML = `
          <td class="py-2.5 px-3 font-mono text-slate-300">${esc(s.student_id)}</td>
          <td class="py-2.5 px-3 font-medium text-white">${esc(s.student_name)}</td>
          <td class="py-2.5 px-3">${esc(groupLabel(s.study_group))}</td>
          <td class="py-2.5 px-3 text-slate-300 max-w-[160px] truncate">${esc(s.task_title)}</td>
          <td class="py-2.5 px-3 font-mono ${s.test_cases_passed_ratio >= 1.0 ? 'text-emerald-400' : 'text-amber-400'}">${esc(Math.round(s.test_cases_passed_ratio * 100))}%</td>
          <td class="py-2.5 px-3 font-mono font-bold ${s.custom_edge_tests_created >= 2 ? 'text-emerald-400' : 'text-rose-400'}">${esc(s.custom_edge_tests_created)}</td>
          <td class="py-2.5 px-3 font-mono ${s.ai_similarity > 85 ? 'text-rose-400 font-bold' : 'text-slate-400'}">${esc(s.ai_similarity)}%</td>
          <td class="py-2.5 px-3 font-mono">${selfEdit}</td>
          <td class="py-2.5 px-3">${s.code_tracing_passed ? '<span class="px-1.5 py-0.5 rounded text-[10px] bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-bold">✓ ĐẠT</span>' : '<span class="text-slate-500 text-[11px]">-</span>'}</td>
          <td class="py-2.5 px-3">${affect}</td>
          <td class="py-2.5 px-3"><span class="px-2 py-0.5 rounded text-[10px] bg-indigo-500/20 text-indigo-300 font-bold">${esc(s.tier)}</span></td>
          <td class="py-2.5 px-3 text-slate-400 font-mono text-[11px]">${esc(s.created_at)}</td>
          <td class="py-2.5 px-3"><a class="text-indigo-300 underline" target="_blank" href="/api/teacher/export-pdf/${encodeURIComponent(s.id)}">PDF</a></td>`;
        tbody.appendChild(tr);
      });
    }

    async function loadQueue(){
      const p = new URLSearchParams();
      const c = document.getElementById('fCourse').value, g = document.getElementById('fGroup').value,
            t = document.getElementById('fTask').value, f = document.getElementById('fFlag').value, r = document.getElementById('fRole').value;
      if (c) p.set('course_id', c); if (g) p.set('study_group', g); if (t) p.set('task_id', t); if (f) p.set('flag', f); if (r) p.set('pending_for', r);
      const rows = await (await api('/api/teacher/submissions?' + p.toString())).json();
      const tb = document.getElementById('queueBody');
      tb.innerHTML = '';
      if (!rows.length) { tb.innerHTML = '<tr><td colspan="10" class="py-3 text-center text-slate-500 italic">Không có bài nộp phù hợp.</td></tr>'; return; }
      rows.forEach(s => {
        const tr = document.createElement('tr');
        tr.className = 'border-b border-slate-700/60 hover:bg-slate-700/30';
        const sc = DOMAINS.map(d => esc(s.ai_scores[d] === undefined ? '—' : s.ai_scores[d])).join(' / ');
        tr.innerHTML = `<td class="py-2 px-2 font-mono">${esc(s.student_id)}</td><td class="py-2 px-2">${esc(s.student_name)}</td>
          <td class="py-2 px-2">${esc(groupLabel(s.study_group))}</td><td class="py-2 px-2 max-w-[180px] truncate">${esc(s.task_title)}</td>
          <td class="py-2 px-2">${esc(s.attempt_number)}</td><td class="py-2 px-2">${esc(s.status)}</td>
          <td class="py-2 px-2 text-amber-300">${esc((s.flags || []).join(', '))}</td><td class="py-2 px-2 font-mono">${sc}</td>
          <td class="py-2 px-2">${s.reviewed_primary ? 'Chính ✓' : ''} ${s.reviewed_secondary ? 'Độc lập ✓' : ''}</td>
          <td class="py-2 px-2"><button class="bg-indigo-600 hover:bg-indigo-500 text-white px-2 py-0.5 rounded" data-id="${esc(s.id)}">Xem & chấm</button></td>`;
        tr.querySelector('button').onclick = () => openDetail(s.id);
        tb.appendChild(tr);
      });
    }

    function section(title, html){ return '<div class="bg-slate-900 rounded-lg p-3 border border-slate-700"><div class="font-bold text-slate-300 mb-1">' + esc(title) + '</div>' + html + '</div>'; }

    async function openDetail(id){
      const r = await api('/api/teacher/submissions/' + encodeURIComponent(id));
      if (!r.ok) { alert('Không tải được bài nộp'); return; }
      const d = await r.json();
      currentDetail = d;
      document.getElementById('dTitle').textContent = d.student_id + ' – ' + d.student_name + ' • ' + d.task_title + ' (lần ' + d.attempt_number + ')';
      const ex = d.execution || {};
      const tests = (ex.standard_results || []).map(t => '<div>' + (t.hidden ? 'Test ẩn' : 'Test') + ' #' + esc(t.test_index) + ': ' + (t.passed ? '✓' : '✗') +
        (t.hidden ? '' : ' in=' + esc(JSON.stringify(t.input_args)) + ' exp=' + esc(JSON.stringify(t.expected_output)) + ' got=' + esc(JSON.stringify(t.actual_output))) +
        (t.error_message ? ' <span class="text-rose-300">' + esc(t.error_message) + '</span>' : '') + '</div>').join('') || esc(ex.message || '');
      const edges = (ex.edge_results || []).map(t => '<div>[Biên] #' + esc(t.test_index) + ' ' + esc(t.edge_description) + ': in=' + esc(JSON.stringify(t.input_args)) +
        ' khai báo=' + esc(JSON.stringify(t.expected_output)) + ' • hợp lệ=' + esc(t.input_valid) + ' • kỳ vọng đúng=' + esc(t.expected_verified) +
        ' • trùng=' + esc(t.duplicate || t.same_as_public_test) + ' • được tính=' + esc(t.counted) + ' • mã SV ' + (t.passed ? '✓' : '✗') + '</div>').join('') || '<i>Không có</i>';
      const ai = d.ai_rubric || {};
      const rub = DOMAINS.map(k => '<tr><td class="pr-2 font-bold">' + esc(k) + '</td><td class="pr-2">' + esc((ai.labels || {})[k] || '') + '</td><td class="pr-2 font-mono">' +
        esc((ai.scores || {})[k]) + '</td><td class="text-slate-400 font-mono">' + esc(JSON.stringify((ai.evidence || {})[k] || {})) + '</td></tr>').join('');
      const tel = d.telemetry || {};
      const telKeys = ['typed_chars','pasted_chars','paste_events','student_self_edit_ratio','ai_prompt_copy_paste_similarity','active_time_s','time_on_task_s','idle_gaps','student_stuck_attempts','scaffolding_tier','telemetry_missing'];
      const telHtml = telKeys.map(k => '<span class="mr-3">' + esc(k) + '=<b>' + esc(tel[k]) + '</b></span>').join('');
      const alerts = (d.rule_alerts || []).map(a => '<div><b>' + esc(a.rule_id) + '</b> [' + esc(a.severity) + '/' + esc(a.intervention) + '] ' + esc(a.message) + '</div>').join('') || '<i>Không có</i>';
      const traces = (d.tracing_logs || []).map(t => '<div>' + esc(t.created_at) + ': ' + (t.passed ? 'ĐẠT' : 'chưa đạt') + ' (' + esc(t.score_percent) + '%)</div>').join('') || '<i>Không có</i>';
      const llm = (d.llm_log || []).map(l => '<div class="border-t border-slate-800 py-1"><span class="text-slate-400">' + esc(l.created_at) + ' ' + esc(l.agent_role) +
        (l.blocked ? ' [bị chặn: ' + esc(l.block_reason) + ']' : '') + (l.fallback ? ' [mẫu]' : '') + '</span><pre class="whitespace-pre-wrap">' + esc(l.response) + '</pre></div>').join('') || '<i>Không có</i>';
      const reviews = (d.reviews || []).map(v => '<div>' + esc(v.created_at) + ' • ' + esc(v.rater_name || v.rater_id) + ' (' + esc(v.rater_role) + ') • ' + esc(v.decision) +
        ' • ' + esc(DOMAINS.map(k => v.scores[k]).join('/')) + ' • ' + esc(v.reason) + '</div>').join('') || '<i>Chưa có</i>';
      document.getElementById('dBody').innerHTML =
        section('Nhóm / vòng', esc(groupLabel(d.study_group)) + ' / ' + esc(d.experiment_round) + ' • trạng thái: ' + esc(d.status)) +
        section('Mã nguồn', '<pre class="whitespace-pre-wrap font-mono text-[11px] text-slate-200 max-h-72 overflow-auto">' + esc(d.code_snippet) + '</pre>') +
        section('Kết quả test chuẩn', tests) + section('Test biên của sinh viên', edges) +
        section('Rubric AI (' + (ai.scoring_method || '') + ', ' + (ai.tier || '') + ')', '<table>' + rub + '</table>') +
        section('Telemetry (máy chủ)', telHtml) + section('Cảnh báo quy tắc', alerts) + section('Code Tracing', traces) +
        section('Nhật ký trợ lý AI', '<div class="max-h-60 overflow-auto">' + llm + '</div>') + section('Các thẩm định đã có', reviews);
      const box = document.getElementById('rScores');
      box.innerHTML = DOMAINS.map(k => '<label class="flex flex-col">' + esc(k) + '<input type="number" min="1" max="4" step="0.1" id="rs_' + k +
        '" value="' + esc((ai.scores || {})[k] ?? '') + '" class="bg-slate-900 border border-slate-700 rounded px-2 py-1"></label>').join('');
      document.getElementById('rReason').value = '';
      document.getElementById('rMsg').textContent = '';
      document.getElementById('detailModal').classList.remove('hidden');
    }
    function closeDetail(){ document.getElementById('detailModal').classList.add('hidden'); }

    async function submitReview(){
      if (!currentDetail) return;
      const scores = {};
      DOMAINS.forEach(k => { const v = document.getElementById('rs_' + k).value; scores[k] = v === '' ? null : parseFloat(v); });
      const body = { rater_role: document.getElementById('rRole').value, decision: document.getElementById('rDecision').value,
                     scores: scores, reason: document.getElementById('rReason').value };
      const r = await api('/api/teacher/submissions/' + encodeURIComponent(currentDetail.id) + '/reviews', {method: 'POST', body: body});
      const d = await r.json();
      document.getElementById('rMsg').textContent = r.ok ? 'Đã lưu thẩm định.' : (typeof d.detail === 'string' ? d.detail : 'Dữ liệu không hợp lệ');
      if (r.ok) { loadQueue(); loadAgreement(); openDetail(currentDetail.id); }
    }

    async function loadAgreement(){
      const d = await (await api('/api/teacher/reviews/agreement')).json();
      let html = '<p class="mb-2">Số bài có cả 2 người chấm: <b>' + esc(d.submissions_with_both_reviews) + '</b>. ' + esc(d.method) + '</p><table class="text-left"><tr class="text-slate-400"><th class="pr-4">Miền</th><th class="pr-4">n</th><th class="pr-4">% đồng thuận</th><th>Kappa (QW)</th></tr>';
      DOMAINS.forEach(k => { const x = d.domains[k]; html += '<tr><td class="pr-4 font-bold">' + esc(k) + '</td><td class="pr-4">' + esc(x.n) + '</td><td class="pr-4">' + esc(x.percent_agreement ?? '—') + '</td><td>' + esc(x.quadratic_weighted_kappa ?? '—') + '</td></tr>'; });
      document.getElementById('agreementBox').innerHTML = html + '</table>';
    }

    async function createStudent(){
      const r = await api('/api/admin/students', {method:'POST', body:{username: document.getElementById('newUser').value.trim(), full_name: document.getElementById('newName').value.trim()}});
      const d = await r.json();
      document.getElementById('accountResult').textContent = r.ok ? (d.username + ',' + d.temp_password) : ('Lỗi: ' + (typeof d.detail === 'string' ? d.detail : 'dữ liệu không hợp lệ'));
    }
    async function importStudents(){
      const r = await api('/api/admin/students/import', {method:'POST', body:{csv_text: document.getElementById('csvImport').value}});
      const d = await r.json();
      if (!r.ok) { document.getElementById('accountResult').textContent = 'Lỗi nhập CSV'; return; }
      document.getElementById('accountResult').textContent = 'username,temp_password\\n' + d.accounts.map(a => a.username + ',' + (a.created ? a.temp_password : '(đã tồn tại)')).join('\\n') +
        (d.errors.length ? '\\nLỗi: ' + d.errors.map(e => 'dòng ' + e.line).join(', ') : '');
    }
    init();
  </script>
</body>
</html>
"""


def _page(template: str) -> HTMLResponse:
    return HTMLResponse(content=template.replace("/*__COMMON_JS__*/", COMMON_JS), status_code=200,
                        headers={"Cache-Control": "no-store"})


@app.get("/", response_class=HTMLResponse)
@app.get("/ide", response_class=HTMLResponse)
def get_ide_page(request: Request):
    if optional_user(request) is None:
        return RedirectResponse(url="/login?next=" + request.url.path, status_code=303)
    return _page(HTML_TEMPLATE)


@app.get("/teacher", response_class=HTMLResponse)
def get_teacher_page(request: Request):
    user = optional_user(request)
    if user is None:
        return RedirectResponse(url="/login?next=/teacher", status_code=303)
    if not user.is_staff:
        return RedirectResponse(url="/", status_code=303)
    return _page(TEACHER_HTML_TEMPLATE)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))
