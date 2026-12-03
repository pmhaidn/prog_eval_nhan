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
import uuid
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
from packages.eval_engine.report_generator import (
    ReportUnavailable, generate_class_report_pdf, generate_student_competency_pdf, generate_student_overall_pdf,
)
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
    language: str = Field("python", pattern="^(python|cpp|java)$")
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
    language: str = Field("python", pattern="^(python|cpp|java)$")
    custom_edge_tests: Optional[List[EdgeTestCaseItem]] = Field(default_factory=list, max_length=MAX_EDGE_TESTS)
    student_request_type: Optional[str] = Field("tu_lam_bai", max_length=32)
    pedagogical_explanation: Optional[str] = Field("", max_length=2000)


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


class TaskCreateIn(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    category: str = Field("Thuật toán", max_length=100)
    difficulty: str = Field("Medium", pattern="^(Easy|Medium|Hard)$")
    io_mode: str = Field("function", pattern="^(function|stdio)$")
    function_name: str = Field(..., min_length=1, max_length=64, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    description: str = Field(..., min_length=10, max_length=8000)
    input_format: str = Field("nums: List[int]", max_length=255)
    output_format: str = Field("int", max_length=255)
    constraints: str = Field("", max_length=500)
    boilerplate_code: str = Field(..., min_length=10, max_length=4000)
    reference_solution: str = Field(..., min_length=10, max_length=8000)
    standard_test_cases: List[Dict[str, Any]] = Field(..., min_length=2, max_length=20)
    edge_case_hints: Optional[List[str]] = Field(default_factory=list, max_length=10)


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

def _multi_boilerplates(t: ProgrammingTask) -> Dict[str, str]:
    fn = t.function_name or "solve"
    inf = (t.input_format or "").lower()
    if (getattr(t, "io_mode", "function") or "function") == "stdio":
        cpp_bp = (
            "#include <iostream>\n#include <vector>\nusing namespace std;\n\n"
            "int main() {\n    ios::sync_with_stdio(false);\n    cin.tie(nullptr);\n"
            "    // TODO: Đọc dữ liệu từ cin và in kết quả ra cout\n"
            "    return 0;\n}\n"
        )
        java_bp = (
            "import java.util.*;\n\n"
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        Scanner sc = new Scanner(System.in);\n"
            "        // TODO: Đọc dữ liệu từ sc và in kết quả bằng System.out.println\n"
            "    }\n}\n"
        )
        return {"python": t.boilerplate_code, "cpp": cpp_bp, "java": java_bp}
    if fn == "two_sum":
        cpp_bp = (
            "class Solution {\npublic:\n"
            "    vector<int> two_sum(vector<int>& nums, int target) {\n"
            "        // TODO: Cài đặt thuật toán bằng unordered_map O(N)\n"
            "        return {};\n    }\n};\n"
        )
        java_bp = (
            "class Solution {\n"
            "    public int[] two_sum(int[] nums, int target) {\n"
            "        // TODO: Cài đặt thuật toán bằng HashMap O(N)\n"
            "        return new int[]{};\n    }\n}\n"
        )
    elif "list" not in inf and "int" in inf:
        cpp_bp = (
            f"class Solution {{\npublic:\n"
            f"    int {fn}(int n) {{\n"
            f"        // TODO: Cài đặt thuật toán tại đây\n"
            f"        return 0;\n    }}\n}};\n"
        )
        java_bp = (
            f"class Solution {{\n"
            f"    public int {fn}(int n) {{\n"
            f"        // TODO: Cài đặt thuật toán tại đây\n"
            f"        return 0;\n    }}\n}}\n"
        )
    elif "list" in inf and "," not in inf:
        cpp_bp = (
            f"class Solution {{\npublic:\n"
            f"    int {fn}(vector<int>& nums) {{\n"
            f"        // TODO: Cài đặt thuật toán tại đây\n"
            f"        return 0;\n    }}\n}};\n"
        )
        java_bp = (
            f"class Solution {{\n"
            f"    public int {fn}(int[] nums) {{\n"
            f"        // TODO: Cài đặt thuật toán tại đây\n"
            f"        return 0;\n    }}\n}}\n"
        )
    else:
        second = "k" if "k:" in inf else "target"
        cpp_bp = (
            f"class Solution {{\npublic:\n"
            f"    int {fn}(vector<int>& nums, int {second}) {{\n"
            f"        // TODO: Cài đặt thuật toán tại đây\n"
            f"        return 0;\n    }}\n}};\n"
        )
        java_bp = (
            f"class Solution {{\n"
            f"    public int {fn}(int[] nums, int {second}) {{\n"
            f"        // TODO: Cài đặt thuật toán tại đây\n"
            f"        return 0;\n    }}\n}}\n"
        )
    return {"python": t.boilerplate_code, "cpp": cpp_bp, "java": java_bp}


def _task_public(t: ProgrammingTask, full: bool) -> Dict[str, Any]:
    all_tests = _all_tests(t)
    pub = _public_tests(t)
    d = {
        "id": t.id, "title": t.title, "slug": t.slug, "category": t.category, "difficulty": t.difficulty,
        "io_mode": getattr(t, "io_mode", "function") or "function",
        "function_name": t.function_name, "description": t.description, "input_format": t.input_format,
        "output_format": t.output_format, "constraints": t.constraints, "boilerplate_code": t.boilerplate_code,
        "boilerplates": _multi_boilerplates(t),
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
                                        reference_solution=task.reference_solution, language=req.language,
                                        io_mode=getattr(task, "io_mode", "function") or "function")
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
                                        reference_solution=task.reference_solution, language=req.language,
                                        io_mode=getattr(task, "io_mode", "function") or "function")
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
        ai_dependency_flag=dep_flag, pedagogical_explanation=req.pedagogical_explanation)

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
        task_title=task.title, code_snippet=req.code_snippet, language=req.language, status=submission_status,
        pedagogical_explanation=((req.pedagogical_explanation or "").strip() or None),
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


@app.get("/api/student/assignments")
def api_get_student_assignments(user=Depends(current_user), db=Depends(get_db)):
    model = build_learner_model_6d(db, user.id)
    return {"assignments": model.get("assignments", [])}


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


@app.get("/api/teacher/tasks")
def list_teacher_tasks(user=Depends(staff_user), db=Depends(get_db)):
    tasks = db.query(ProgrammingTask).order_by(ProgrammingTask.created_at).all()
    return [{
        "id": t.id,
        "title": t.title,
        "category": t.category,
        "difficulty": t.difficulty,
        "io_mode": getattr(t, "io_mode", "function") or "function",
        "function_name": t.function_name,
        "description": t.description,
        "input_format": t.input_format,
        "output_format": t.output_format,
        "constraints": t.constraints,
        "boilerplate_code": t.boilerplate_code,
        "reference_solution": t.reference_solution or "",
        "standard_test_cases": _loads(t.standard_test_cases, []),
        "edge_case_hints": _loads(t.edge_case_hints, []),
    } for t in tasks]


@app.post("/api/teacher/tasks")
def create_teacher_task(req: TaskCreateIn, user=Depends(staff_user), db=Depends(get_db)):
    tid = f"TASK_CUSTOM_{uuid.uuid4().hex[:8].upper()}"
    slug = f"{req.function_name.lower().replace('_', '-')}-{uuid.uuid4().hex[:6]}"
    task = ProgrammingTask(
        id=tid,
        title=req.title.strip(),
        slug=slug,
        category=req.category.strip() or "Thuật toán",
        difficulty=req.difficulty,
        io_mode=req.io_mode,
        function_name=req.function_name.strip(),
        description=req.description.strip(),
        input_format=req.input_format.strip(),
        output_format=req.output_format.strip(),
        constraints=req.constraints.strip(),
        boilerplate_code=req.boilerplate_code,
        reference_solution=req.reference_solution,
        standard_test_cases=json.dumps(req.standard_test_cases, ensure_ascii=False),
        edge_case_hints=json.dumps(req.edge_case_hints or [], ensure_ascii=False),
        hint_outline=json.dumps({"concept": [], "algorithm": [], "debug": []}, ensure_ascii=False),
    )
    db.add(task)
    db.commit()
    audit(db, RM, user.id, "TASK_CREATE", "task", task.id, after={"title": task.title, "function_name": task.function_name})
    return {"success": True, "id": task.id, "title": task.title}


@app.put("/api/teacher/tasks/{task_id}")
def update_teacher_task(task_id: str, req: TaskCreateIn, user=Depends(staff_user), db=Depends(get_db)):
    task = _task_or_404(db, task_id)
    task.title = req.title.strip()
    task.category = req.category.strip() or "Thuật toán"
    task.difficulty = req.difficulty
    task.io_mode = req.io_mode
    task.function_name = req.function_name.strip()
    task.description = req.description.strip()
    task.input_format = req.input_format.strip()
    task.output_format = req.output_format.strip()
    task.constraints = req.constraints.strip()
    task.boilerplate_code = req.boilerplate_code
    task.reference_solution = req.reference_solution
    task.standard_test_cases = json.dumps(req.standard_test_cases, ensure_ascii=False)
    task.edge_case_hints = json.dumps(req.edge_case_hints or [], ensure_ascii=False)
    db.commit()
    audit(db, RM, user.id, "TASK_UPDATE", "task", task.id, after={"title": task.title, "io_mode": task.io_mode})
    return {"success": True, "id": task.id, "title": task.title}


@app.delete("/api/teacher/tasks/{task_id}")
def delete_teacher_task(task_id: str, user=Depends(staff_user), db=Depends(get_db)):
    task = _task_or_404(db, task_id)
    sub_count = db.query(Submission).filter(Submission.task_id == task.id).count()
    if sub_count > 0:
        raise HTTPException(409, f"Không thể xóa vì đã có {sub_count} lượt nộp bài cho bài toán này.")
    db.delete(task)
    db.commit()
    audit(db, RM, user.id, "TASK_DELETE", "task", task_id)
    return {"success": True, "id": task_id}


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


@app.get("/api/teacher/class-report.pdf")
def export_class_report_pdf(
    course_id: Optional[int] = Query(None),
    study_group: Optional[str] = Query(None),
    user=Depends(staff_user),
    db=Depends(get_db),
):
    rep = class_report_data(db, course_id=course_id, study_group=study_group)
    try:
        pdf_bytes = generate_class_report_pdf(rep)
    except ReportUnavailable as e:
        raise HTTPException(503, str(e))
    audit(db, RM, user.id, "EXPORT_CLASS_PDF", "export", None)
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="Bao_Cao_Lop_TN_DC.pdf"'})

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
        "pedagogical_explanation": s.pedagogical_explanation or "",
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
    {"name": "has_explanation", "label": "Có diễn giải mã giả / sư phạm (>=10 ký tự)", "type": "binary", "values": "0|1", "source": "submissions.pedagogical_explanation"},
    {"name": "explanation_len", "label": "Độ dài diễn giải sư phạm (ký tự)", "type": "integer", "values": ">=0", "source": "submissions.pedagogical_explanation"},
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
            "has_explanation": len((s.pedagogical_explanation or "").strip()) >= 10,
            "explanation_len": len((s.pedagogical_explanation or "").strip()),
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

def _build_submission_pdf_bytes(sub: Submission, db) -> bytes:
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
        "self_edit_ratio": sub.student_self_edit_ratio,
        "ai_similarity": sub.ai_similarity or 0.0,
        "ai_dependency_flag": bool(tel.get("ai_dependency_flag")),
        "code_tracing_passed": bool(sub.code_tracing_passed),
        "affective_state": sub.affective_state, "time_on_task_s": sub.debug_duration_sec,
        "competency_tier": sub.overall_competency_tier,
        "overall_score": (sum(vals) / len(vals)) if vals else None,
        "rubric_scores": scores, "domain_labels": RubricEvaluator.domain_labels(),
        "scoring_method": sub.scoring_method, "framework_id": RubricEvaluator.RUBRIC["framework_id"],
        "teacher_review": _review_dict(latest_review, db),
        "pedagogical_explanation": sub.pedagogical_explanation or "",
        "behavior_profile": behavior_profile(db, sub.student_id),
        "allow_ai_narrative": True,
    }
    return generate_student_competency_pdf(data)


def _build_student_overall_pdf_bytes(student: User, db) -> bytes:
    lm = build_learner_model_6d(db, student.id)
    sk = skills_progress(db, student.id)
    bh = behavior_profile(db, student.id)
    subs_count = db.query(Submission).filter(Submission.student_id == str(student.id)).count()
    enr = enrollment_of(db, RM, student.id)
    grp = ("Thực nghiệm (TN)" if enr.study_group == "EXPERIMENTAL" else "Đối chứng (ĐC)") if enr else "—"
    return generate_student_overall_pdf({
        "student_id": student.id,
        "student_name": student.full_name or student.username,
        "submissions_count": subs_count,
        "study_group_label": grp,
        "dimensions": lm.get("dimensions", []),
        "needs": lm.get("needs", []),
        "skills": sk.get("skills", []),
        "behavior": bh,
    })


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
    try:
        pdf_bytes = _build_submission_pdf_bytes(sub, db)
    except ReportUnavailable as e:
        raise HTTPException(503, str(e))
    audit(db, RM, user.id, "EXPORT_PDF", "submission", sub.id)
    safe_name = "".join(ch for ch in str(sub.id) if ch.isalnum() or ch in "_-")
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="Bao_Cao_Nang_Luc_{safe_name}.pdf"'})


@app.get("/api/student/export-pdf/{sub_id}")
def export_student_submission_pdf(sub_id: str, user=Depends(current_user), db=Depends(get_db)):
    sub = db.query(Submission).filter(Submission.id == sub_id).first()
    if not sub:
        raise HTTPException(404, "Không tìm thấy bài nộp.")
    if str(sub.student_id) != str(user.id):
        raise HTTPException(403, "Bạn chỉ có thể tải báo cáo bài nộp của chính mình.")
    try:
        pdf_bytes = _build_submission_pdf_bytes(sub, db)
    except ReportUnavailable as e:
        raise HTTPException(503, str(e))
    safe_name = "".join(ch for ch in str(sub.id) if ch.isalnum() or ch in "_-")
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="Bao_Cao_Bai_Nop_{safe_name}.pdf"'})


@app.get("/api/student/my-report.pdf")
def export_my_overall_pdf(user=Depends(current_user), db=Depends(get_db)):
    student = db.query(User).filter(User.id == user.id).first()
    if not student:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    try:
        pdf_bytes = _build_student_overall_pdf_bytes(student, db)
    except ReportUnavailable as e:
        raise HTTPException(503, str(e))
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="Bao_Cao_Ho_So_6D.pdf"'})


@app.get("/api/teacher/student-report/{student_id}.pdf")
def export_teacher_student_overall_pdf(student_id: str, user=Depends(staff_user), db=Depends(get_db)):
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(404, "Không tìm thấy sinh viên.")
    try:
        pdf_bytes = _build_student_overall_pdf_bytes(student, db)
    except ReportUnavailable as e:
        raise HTTPException(503, str(e))
    audit(db, RM, user.id, "EXPORT_STUDENT_PDF", "student", student.id)
    safe_name = "".join(ch for ch in str(student.id) if ch.isalnum() or ch in "_-")
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="Ho_So_6D_{safe_name}.pdf"'})


# ------------------------------------------------------------------------------
# Web IDE HTML Interface
# ------------------------------------------------------------------------------

from packages.eval_engine.web_ui import HTML_TEMPLATE, TEACHER_HTML_TEMPLATE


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
