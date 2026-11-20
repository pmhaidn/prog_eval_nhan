# -*- coding: utf-8 -*-
"""
HỆ THỐNG ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH VỚI AI TÁC TỬ
Standalone Web Application & Sandbox Chấm Test Case / Edge Case Tự động
Tenant: prog_eval_agent | NCS Nguyễn Trọng Nhân
Đại học Sư phạm - Đại học Đà Nẵng
"""

import os
import sys
import json
import time
import uuid
import datetime
from typing import Dict, Any, List, Optional

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

# Add current path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from packages.eval_engine.database import (
    SessionLocal, init_db, User, ProgrammingTask, TestCaseModel, Submission,
    RuleAlertLog, CodeTracingLog, AffectiveLog
)
from packages.eval_engine.code_sandbox import ProgrammingCodeSandbox
from packages.eval_engine.edge_case_analyzer import EdgeCaseAnalyzer
from packages.eval_engine.pedagogical_guard import PedagogicalRuleGuard
from packages.eval_engine.rubric_evaluator import RubricEvaluator
from packages.eval_engine.db_seeder import seed_database
from packages.eval_engine.ai_dependency_detector import AIDependencyDetector
from packages.eval_engine.code_tracing_engine import CodeTracingEngine
from packages.eval_engine.report_generator import generate_student_competency_pdf

# Khởi tạo DB & Seed
init_db()
seed_database()

app = FastAPI(
    title="Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử (prog_eval_agent)",
    description="Web IDE & Sandbox tự động kiểm tra Test Case, Edge Cases, Chống Lệ thuộc AI & Code Tracing cho SV Sư phạm Tin học",
    version="1.1.0"
)

sandbox = ProgrammingCodeSandbox(timeout_seconds=3.0)


# ------------------------------------------------------------------------------
# Pydantic Schemas
# ------------------------------------------------------------------------------

class EdgeTestCaseItem(BaseModel):
    input_args: Any
    expected_output: Any
    edge_description: Optional[str] = ""


class SandboxRunRequest(BaseModel):
    task_id: str
    code_snippet: str
    custom_edge_tests: Optional[List[EdgeTestCaseItem]] = []


class TelemetryAnalyzeRequest(BaseModel):
    task_id: str
    student_id: Optional[str] = "SPTH_SV_2026_01"
    current_code: str
    keystrokes: Optional[int] = 0
    pasted_chars: Optional[int] = 0
    typed_chars: Optional[int] = 0
    pasted_snippets: Optional[List[str]] = []
    debug_duration_sec: Optional[float] = 0.0
    idle_hesitation_sec: Optional[float] = 0.0
    consecutive_errors: Optional[int] = 0
    run_count: Optional[int] = 0
    backspace_ratio: Optional[float] = 0.0


class CodeTracingVerifyRequest(BaseModel):
    task_id: str
    challenge_id: str
    student_id: Optional[str] = "SPTH_SV_2026_01"
    answers: Dict[str, Any]


class AIAssistantPromptRequest(BaseModel):
    task_id: str
    student_id: Optional[str] = "SPTH_SV_2026_01"
    prompt_text: str
    request_type: Optional[str] = "ask_hint"  # 'ask_hint', 'request_code', 'explain_error'


class SubmissionRequest(BaseModel):
    student_id: str
    student_name: str
    task_id: str
    code_snippet: str
    custom_edge_tests: Optional[List[EdgeTestCaseItem]] = []
    student_self_edit_ratio: Optional[float] = 1.0
    ai_similarity: Optional[float] = 0.0
    student_request_type: Optional[str] = "tu_lam_bai"
    code_tracing_passed: Optional[bool] = False
    code_tracing_challenge_id: Optional[str] = None
    debug_duration_sec: Optional[float] = 0.0
    affective_state: Optional[str] = "ENGAGED_FLOW"
    pasted_snippets: Optional[List[str]] = []
    keystrokes: Optional[int] = 0
    pasted_chars: Optional[int] = 0


# ------------------------------------------------------------------------------
# API Endpoints
# ------------------------------------------------------------------------------

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "system": "prog_eval_agent",
        "tenant": "prog_eval_agent",
        "timestamp": datetime.datetime.utcnow().isoformat()
    }


@app.get("/api/tasks")
def list_tasks():
    db = SessionLocal()
    try:
        tasks = db.query(ProgrammingTask).all()
        res = []
        for t in tasks:
            std_tests = json.loads(t.standard_test_cases or "[]")
            hints = json.loads(t.edge_case_hints or "[]")
            res.append({
                "id": t.id,
                "title": t.title,
                "slug": t.slug,
                "category": t.category,
                "difficulty": t.difficulty,
                "function_name": t.function_name,
                "description": t.description,
                "input_format": t.input_format,
                "output_format": t.output_format,
                "constraints": t.constraints,
                "boilerplate_code": t.boilerplate_code,
                "standard_tests_count": len(std_tests),
                "sample_tests": std_tests[:2],
                "edge_case_hints": hints
            })
        return res
    finally:
        db.close()


@app.get("/api/tasks/{task_id}")
def get_task_detail(task_id: str):
    db = SessionLocal()
    try:
        task = db.query(ProgrammingTask).filter(ProgrammingTask.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        std_tests = json.loads(task.standard_test_cases or "[]")
        hints = json.loads(task.edge_case_hints or "[]")
        return {
            "id": task.id,
            "title": task.title,
            "slug": task.slug,
            "category": task.category,
            "difficulty": task.difficulty,
            "function_name": task.function_name,
            "description": task.description,
            "input_format": task.input_format,
            "output_format": task.output_format,
            "constraints": task.constraints,
            "boilerplate_code": task.boilerplate_code,
            "standard_tests": std_tests,
            "edge_case_hints": hints
        }
    finally:
        db.close()


@app.post("/api/sandbox/run-tests")
def run_sandbox_tests(req: SandboxRunRequest):
    """
    Chạy thử nghiệm mã nguồn với bộ test chuẩn và bộ test biên mà không lưu lịch sử nộp bài.
    """
    db = SessionLocal()
    try:
        task = db.query(ProgrammingTask).filter(ProgrammingTask.id == req.task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        std_tests = json.loads(task.standard_test_cases or "[]")
        custom_edge_dicts = [t.model_dump() if hasattr(t, 'model_dump') else t.dict() for t in (req.custom_edge_tests or [])]

        # Phân tích test biên
        edge_analysis = EdgeCaseAnalyzer.analyze_submission_edge_cases(custom_edge_dicts)

        # Chạy trong sandbox
        exec_res = sandbox.execute_and_test(
            student_code=req.code_snippet,
            standard_tests=std_tests,
            custom_edge_tests=custom_edge_dicts,
            function_name=task.function_name
        )

        exec_res["edge_analysis"] = edge_analysis
        return exec_res
    finally:
        db.close()


@app.post("/api/telemetry/analyze")
def analyze_telemetry(req: TelemetryAnalyzeRequest):
    """
    Theo dõi telemetry thao tác gõ/dán code trong Web IDE thời gian thực:
    - Tính student_self_edit_ratio
    - Tính ai_prompt_copy_paste_similarity
    - Nhận diện trạng thái cảm xúc không xâm lấn (affect)
    """
    db = SessionLocal()
    try:
        task = db.query(ProgrammingTask).filter(ProgrammingTask.id == req.task_id).first()
        ref_solutions = [task.reference_solution] if (task and task.reference_solution) else []

        # 1. Tính toán student_self_edit_ratio
        self_edit_ratio = AIDependencyDetector.calculate_self_edit_ratio(
            keystrokes=req.keystrokes or 0,
            pasted_chars=req.pasted_chars or 0,
            total_code_length=len(req.current_code or ""),
            typed_chars=req.typed_chars or 0,
            pasted_snippets=req.pasted_snippets or [],
            current_code=req.current_code or ""
        )

        # 2. Tính toán ai_prompt_copy_paste_similarity
        ai_similarity = AIDependencyDetector.calculate_ai_similarity(
            student_code=req.current_code or "",
            reference_solutions=ref_solutions,
            pasted_snippets=req.pasted_snippets or []
        )

        # 3. Nhận diện cảm xúc không xâm lấn (Non-Intrusive Affect Detection)
        affect_res = AIDependencyDetector.detect_affective_state(
            debug_duration_sec=req.debug_duration_sec or 0.0,
            idle_hesitation_sec=req.idle_hesitation_sec or 0.0,
            consecutive_errors=req.consecutive_errors or 0,
            run_count=req.run_count or 0,
            backspace_ratio=req.backspace_ratio or 0.0
        )

        # Kiểm tra ngưỡng RULE_AI_DEPENDENCY_WARNING (> 0.85 similarity & < 0.15 self-edit)
        is_ai_dependency_warning = (ai_similarity > AIDependencyDetector.AI_SIMILARITY_THRESHOLD and
                                    self_edit_ratio < AIDependencyDetector.SELF_EDIT_LOW_THRESHOLD)

        # Ghi log cảm xúc nếu có dấu hiệu bối rối hoặc nản chí
        if affect_res["should_intervene"]:
            db.add(AffectiveLog(
                student_id=req.student_id or "SPTH_SV_2026_01",
                task_id=req.task_id,
                affective_state=affect_res["affective_state"],
                debug_duration_sec=req.debug_duration_sec or 0.0,
                idle_hesitation_sec=req.idle_hesitation_sec or 0.0,
                consecutive_errors=req.consecutive_errors or 0,
                scaffolding_message=affect_res["pedagogical_empathy_scaffold"]
            ))
            db.commit()

        return {
            "task_id": req.task_id,
            "student_self_edit_ratio": self_edit_ratio,
            "ai_prompt_copy_paste_similarity": ai_similarity,
            "is_ai_dependency_warning": is_ai_dependency_warning,
            "affective_state": affect_res["affective_state"],
            "affect_details": affect_res,
            "pedagogical_empathy_scaffold": affect_res["pedagogical_empathy_scaffold"],
            "should_trigger_code_tracing": is_ai_dependency_warning
        }
    finally:
        db.close()


@app.get("/api/code-tracing/challenge")
def get_code_tracing_challenge(task_id: str):
    """
    Sinh bài tập Code Tracing / Mental Execution khi phát hiện vi phạm phụ thuộc AI
    hoặc khi sinh viên muốn tự luyện tập giải thích dòng mã.
    """
    challenge = CodeTracingEngine.get_or_generate_challenge(task_id)
    return challenge


@app.post("/api/code-tracing/verify")
def verify_code_tracing(req: CodeTracingVerifyRequest):
    """
    Thẩm định câu trả lời thử thách Code Tracing của sinh viên.
    Nếu vượt qua (score >= 75%) -> giải tỏa cảnh báo RULE_AI_DEPENDENCY_WARNING.
    """
    db = SessionLocal()
    try:
        result = CodeTracingEngine.verify_student_trace(
            task_id=req.task_id,
            challenge_id=req.challenge_id,
            student_answers=req.answers
        )

        # Lưu vết kết quả Mental Execution
        log_entry = CodeTracingLog(
            student_id=req.student_id or "SPTH_SV_2026_01",
            task_id=req.task_id,
            challenge_id=req.challenge_id,
            passed=result["passed"],
            score_percent=result["score_percent"],
            answers_json=json.dumps(req.answers, ensure_ascii=False),
            feedback_json=json.dumps(result.get("feedback_items", []), ensure_ascii=False)
        )
        db.add(log_entry)
        db.commit()

        result["log_id"] = log_entry.id
        return result
    finally:
        db.close()


@app.post("/api/ai-assistant/prompt")
def ai_assistant_prompt(req: AIAssistantPromptRequest):
    """
    Tác tử Trợ giảng AI Socratic: Cung cấp giải thích, gợi ý hoặc phản hồi code.
    Tuân thủ RULE_NO_DIRECT_CODE_SOLUTION: Chặn giải hộ hoàn chỉnh, chuyển sang mã giả hoặc câu hỏi phản tư.
    """
    db = SessionLocal()
    try:
        task = db.query(ProgrammingTask).filter(ProgrammingTask.id == req.task_id).first()
        prompt_lower = req.prompt_text.lower()

        # Kiểm tra xem sinh viên có đang xin code giải sẵn hay không
        is_asking_full_code = any(kw in prompt_lower for kw in ["cho xin code", "giải hộ", "viết code giúp", "cho đáp án", "full code"])

        if is_asking_full_code or req.request_type == "request_code":
            # Can thiệp sư phạm Socratic: Chặn code nguyên khối, trả về phân tích thuật toán
            ai_reply = {
                "blocked_full_code": True,
                "rule_intervention": "RULE_NO_DIRECT_CODE_SOLUTION",
                "message": (
                    "Theo Quy tắc Sư phạm Chống Lệ thuộc AI: AI không thể cung cấp toàn bộ đoạn mã Python giải sẵn. "
                    "Tuy nhiên, đây là mã giả (pseudocode) và phân tích các bước thuật toán:\n\n"
                    "1. Khởi tạo 2 con trỏ: left = 0, right = n - 1\n"
                    "2. Trong khi left <= right:\n"
                    "   - Tính mid = (left + right) // 2\n"
                    "   - Nếu nums[mid] == target -> Trả về mid\n"
                    "   - Kiểm tra nửa nào đã sắp xếp: nums[left] <= nums[mid]\n"
                    "   - Rút gọn phạm vi tìm kiếm theo nửa tương ứng\n"
                    "3. Nếu không tìm thấy -> Trả về -1\n\n"
                    "Hãy tự cài đặt các dòng mã Python trên Web IDE!"
                ),
                "sample_reference_for_testing": task.reference_solution if task else ""
            }
        else:
            ai_reply = {
                "blocked_full_code": False,
                "message": (
                    f"Gợi ý tư duy cho bài toán '{task.title if task else req.task_id}': "
                    "Hãy chú ý phân chia mảng thành 2 nửa và kiểm tra xem nửa nào đang duy trì tính sắp xếp đơn điệu. "
                    "Đặc biệt đừng quên các trường hợp biên như mảng chỉ có 1 phần tử hoặc mảng rỗng!"
                )
            }
        return ai_reply
    finally:
        db.close()


@app.post("/api/sandbox/submit")
def submit_and_evaluate(req: SubmissionRequest):
    """
    Nộp bài chính thức: Chạy toàn bộ test, rà soát 4 quy tắc sư phạm
    (đặc biệt RULE_MANDATORY_EDGE_CASE_TEST & RULE_AI_DEPENDENCY_WARNING),
    chấm điểm Rubric PROG-COMP-AI-SPTH-2026 và lưu vào cơ sở dữ liệu.
    """
    db = SessionLocal()
    try:
        task = db.query(ProgrammingTask).filter(ProgrammingTask.id == req.task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        std_tests = json.loads(task.standard_test_cases or "[]")
        custom_edge_dicts = [t.model_dump() if hasattr(t, 'model_dump') else t.dict() for t in (req.custom_edge_tests or [])]

        # 1. Phân tích test biên
        edge_analysis = EdgeCaseAnalyzer.analyze_submission_edge_cases(custom_edge_dicts)
        edge_count = edge_analysis["custom_edge_tests_created"]

        # 2. Chạy sandbox
        exec_res = sandbox.execute_and_test(
            student_code=req.code_snippet,
            standard_tests=std_tests,
            custom_edge_tests=custom_edge_dicts,
            function_name=task.function_name
        )

        std_pass_ratio = exec_res.get("test_cases_passed_ratio", 0.0)
        edge_pass_ratio = exec_res.get("edge_tests_passed_ratio", 0.0)

        # 3. Tính toán Telemetry AI Dependency nếu chưa được chỉ định
        ai_sim = float(req.ai_similarity if req.ai_similarity is not None else 0.0)
        if ai_sim == 0.0 and req.pasted_snippets:
            ref_solutions = [task.reference_solution] if task.reference_solution else []
            ai_sim = AIDependencyDetector.calculate_ai_similarity(
                student_code=req.code_snippet,
                reference_solutions=ref_solutions,
                pasted_snippets=req.pasted_snippets
            )

        self_edit = float(req.student_self_edit_ratio if req.student_self_edit_ratio is not None else 1.0)
        if (req.keystrokes or req.pasted_chars) and req.student_self_edit_ratio == 1.0 and (req.pasted_chars or 0) > 0:
            self_edit = AIDependencyDetector.calculate_self_edit_ratio(
                keystrokes=req.keystrokes or 0,
                pasted_chars=req.pasted_chars or 0,
                total_code_length=len(req.code_snippet),
                pasted_snippets=req.pasted_snippets,
                current_code=req.code_snippet
            )

        # 4. Đánh giá Bộ Quy tắc Sư phạm (Pedagogical Rule Guard)
        guard_context = {
            "test_cases_passed_ratio": std_pass_ratio,
            "custom_edge_tests_created": edge_count,
            "ai_prompt_copy_paste_similarity": ai_sim,
            "student_self_edit_ratio": self_edit,
            "student_request_type": req.student_request_type,
            "student_stuck_attempts": 1 if std_pass_ratio < 1.0 else 0,
            "current_scaffolding_tier": "HINT_1_CONCEPTUAL",
            "code_tracing_passed": bool(req.code_tracing_passed),
            "debug_duration_sec": float(req.debug_duration_sec or 0.0),
            "affective_state": req.affective_state or "ENGAGED_FLOW"
        }
        rule_alerts = PedagogicalRuleGuard.evaluate_rules(guard_context)

        # Kiểm tra các cảnh báo kích hoạt
        is_edge_rule_triggered = any(a["rule_id"] == "RULE_MANDATORY_EDGE_CASE_TEST" for a in rule_alerts)
        is_ai_dep_blocking = any(
            a["rule_id"] == "RULE_AI_DEPENDENCY_WARNING" and a.get("status") == "ACTIVE_BLOCKING"
            for a in rule_alerts
        )

        # 5. Chấm điểm năng lực Rubric PROG-COMP-AI-SPTH-2026
        rubric_eval = RubricEvaluator.evaluate(
            code_str=req.code_snippet,
            test_passed_ratio=std_pass_ratio,
            custom_edge_count=edge_count,
            edge_passed_ratio=edge_pass_ratio,
            execution_time_ms=exec_res.get("execution_time_ms", 0.0),
            self_edit_ratio=self_edit,
            ai_similarity=ai_sim,
            code_tracing_passed=bool(req.code_tracing_passed)
        )

        # Xác định trạng thái nộp bài
        code_tracing_challenge = None
        if not exec_res.get("success", False):
            submission_status = "error"
        elif is_ai_dep_blocking:
            submission_status = "code_tracing_required"
            code_tracing_challenge = CodeTracingEngine.get_or_generate_challenge(task.id, req.code_snippet)
        elif is_edge_rule_triggered:
            submission_status = "edge_case_required"
        elif std_pass_ratio >= 1.0 and edge_pass_ratio >= 0.8:
            submission_status = "passed_mastery"
        elif std_pass_ratio >= 1.0:
            submission_status = "passed"
        else:
            submission_status = "in_progress"

        # 6. Lưu vào CSDL
        sub_record = Submission(
            student_id=req.student_id,
            student_name=req.student_name,
            task_id=task.id,
            task_title=task.title,
            code_snippet=req.code_snippet,
            language="python",
            status=submission_status,
            execution_time_ms=exec_res.get("execution_time_ms", 0.0),
            memory_kb=exec_res.get("memory_kb", 0.0),
            standard_tests_passed=exec_res.get("standard_tests_passed", 0),
            standard_tests_total=exec_res.get("standard_tests_total", 0),
            test_cases_passed_ratio=std_pass_ratio,
            custom_edge_tests_created=edge_count,
            custom_edge_cases=json.dumps(custom_edge_dicts, ensure_ascii=False),
            edge_tests_passed=exec_res.get("edge_tests_passed", 0),
            edge_tests_total=exec_res.get("edge_tests_total", 0),
            edge_tests_passed_ratio=edge_pass_ratio,
            is_edge_rule_triggered=is_edge_rule_triggered,
            rule_alerts=json.dumps(rule_alerts, ensure_ascii=False),
            rubric_scores=json.dumps(rubric_eval["domain_scores"], ensure_ascii=False),
            overall_competency_tier=rubric_eval["overall_tier"],
            student_self_edit_ratio=self_edit,
            ai_similarity=ai_sim,
            code_tracing_passed=bool(req.code_tracing_passed),
            code_tracing_challenge_id=req.code_tracing_challenge_id,
            affective_state=req.affective_state or "ENGAGED_FLOW",
            debug_duration_sec=float(req.debug_duration_sec or 0.0)
        )
        db.add(sub_record)

        # Ghi log các cảnh báo sư phạm
        for alert in rule_alerts:
            db.add(RuleAlertLog(
                submission_id=sub_record.id,
                student_id=req.student_id,
                task_id=task.id,
                rule_id=alert["rule_id"],
                severity=alert["severity"],
                intervention=alert["intervention"],
                message=alert["message"]
            ))

        db.commit()

        return {
            "submission_id": sub_record.id,
            "status": submission_status,
            "execution": exec_res,
            "edge_analysis": edge_analysis,
            "pedagogical_rule_alerts": rule_alerts,
            "is_edge_rule_triggered": is_edge_rule_triggered,
            "is_ai_dependency_triggered": is_ai_dep_blocking,
            "code_tracing_challenge": code_tracing_challenge,
            "student_self_edit_ratio": self_edit,
            "ai_prompt_copy_paste_similarity": ai_sim,
            "code_tracing_passed": bool(req.code_tracing_passed),
            "affective_state": req.affective_state or "ENGAGED_FLOW",
            "rubric_assessment": rubric_eval
        }
    finally:
        db.close()


@app.get("/api/submissions/{student_id}")
def get_student_submissions(student_id: str):
    db = SessionLocal()
    try:
        subs = db.query(Submission).filter(Submission.student_id == student_id).order_by(Submission.created_at.desc()).all()
        res = []
        for s in subs:
            res.append({
                "id": s.id,
                "task_id": s.task_id,
                "task_title": s.task_title,
                "status": s.status,
                "test_cases_passed_ratio": s.test_cases_passed_ratio,
                "custom_edge_tests_created": s.custom_edge_tests_created,
                "is_edge_rule_triggered": s.is_edge_rule_triggered,
                "overall_competency_tier": s.overall_competency_tier,
                "created_at": s.created_at.isoformat() if s.created_at else None
            })
        return res
    finally:
        db.close()


@app.get("/api/teacher/summary")
def get_teacher_summary():
    db = SessionLocal()
    try:
        subs = db.query(Submission).all()
        total_subs = len(subs)
        edge_rule_triggers = db.query(RuleAlertLog).filter(RuleAlertLog.rule_id == "RULE_MANDATORY_EDGE_CASE_TEST").count()
        ai_dep_triggers = db.query(RuleAlertLog).filter(RuleAlertLog.rule_id == "RULE_AI_DEPENDENCY_WARNING").count()
        code_tracing_passed_count = db.query(CodeTracingLog).filter(CodeTracingLog.passed == True).count()
        
        # Affective states distribution
        affect_counts = {
            "ENGAGED_FLOW": db.query(Submission).filter(Submission.affective_state == "ENGAGED_FLOW").count(),
            "CONFUSED_STRUGGLING": db.query(Submission).filter(Submission.affective_state == "CONFUSED_STRUGGLING").count(),
            "FRUSTRATED_STUCK": db.query(Submission).filter(Submission.affective_state == "FRUSTRATED_STUCK").count()
        }
        
        avg_edges = sum(s.custom_edge_tests_created for s in subs) / max(total_subs, 1)
        avg_ai_sim = sum((s.ai_similarity or 0.0) for s in subs) / max(total_subs, 1)
        avg_self_edit = sum((s.student_self_edit_ratio or 1.0) for s in subs) / max(total_subs, 1)

        recent = []
        for s in sorted(subs, key=lambda x: x.created_at or datetime.datetime.min, reverse=True)[:15]:
            recent.append({
                "id": s.id,
                "student_id": s.student_id,
                "student_name": s.student_name,
                "task_title": s.task_title,
                "status": s.status,
                "test_cases_passed_ratio": s.test_cases_passed_ratio,
                "custom_edge_tests_created": s.custom_edge_tests_created,
                "is_edge_rule_triggered": s.is_edge_rule_triggered,
                "ai_similarity": round((s.ai_similarity or 0.0) * 100, 1),
                "student_self_edit_ratio": round((s.student_self_edit_ratio or 1.0) * 100, 1),
                "code_tracing_passed": bool(s.code_tracing_passed),
                "affective_state": s.affective_state or "ENGAGED_FLOW",
                "debug_duration_sec": s.debug_duration_sec or 0.0,
                "tier": s.overall_competency_tier,
                "created_at": s.created_at.strftime("%Y-%m-%d %H:%M:%S") if s.created_at else ""
            })

        return {
            "total_submissions": total_subs,
            "average_custom_edges_per_sub": round(avg_edges, 2),
            "edge_rule_triggers_count": edge_rule_triggers,
            "ai_dependency_alerts_count": ai_dep_triggers,
            "code_tracing_passed_count": code_tracing_passed_count,
            "average_ai_similarity_percent": round(avg_ai_sim * 100, 1),
            "average_self_edit_percent": round(avg_self_edit * 100, 1),
            "affective_summary": affect_counts,
            "recent_submissions": recent
        }
    finally:
        db.close()


@app.get("/api/teacher/export-spss")
def export_spss_csv():
    db = SessionLocal()
    try:
        subs = db.query(Submission).all()
        lines = [
            "Student_ID,Student_Name,Task_ID,Tests_Passed_Ratio,Custom_Edge_Tests_Created,Edge_Passed_Ratio,Edge_Rule_Triggered,AI_Similarity,Self_Edit_Ratio,Code_Tracing_Passed,Affective_State,Debug_Duration_Sec,Execution_Time_MS,D1,D2,D3,D4,D5,D6,Competency_Tier,Created_At"
        ]
        for s in subs:
            scores = json.loads(s.rubric_scores or "{}")
            lines.append(
                f"{s.student_id},{s.student_name},{s.task_id},{s.test_cases_passed_ratio},"
                f"{s.custom_edge_tests_created},{s.edge_tests_passed_ratio},"
                f"{1 if s.is_edge_rule_triggered else 0},"
                f"{s.ai_similarity or 0.0},{s.student_self_edit_ratio or 1.0},"
                f"{1 if s.code_tracing_passed else 0},{s.affective_state or 'ENGAGED_FLOW'},{s.debug_duration_sec or 0.0},"
                f"{s.execution_time_ms},"
                f"{scores.get('D1', 0)},{scores.get('D2', 0)},{scores.get('D3', 0)},"
                f"{scores.get('D4', 0)},{scores.get('D5', 0)},{scores.get('D6', 0)},"
                f"{s.overall_competency_tier},{s.created_at}"
            )
        csv_data = "\n".join(lines)
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=spss_master_empirical_prog_eval.csv"}
        )
    finally:
        db.close()


@app.get("/api/teacher/export-pdf/{sub_id}")
def export_submission_pdf(sub_id: str):
    """Xuất Báo cáo Đánh giá Năng lực Lập trình Cá nhân hóa PDF A4."""
    db = SessionLocal()
    try:
        sub = None
        if sub_id == "latest":
            sub = db.query(Submission).order_by(Submission.created_at.desc()).first()
        else:
            sub = db.query(Submission).filter(
                (Submission.id == sub_id) | (Submission.student_id == sub_id)
            ).order_by(Submission.created_at.desc()).first()

        if not sub:
            # Fallback tạo dữ liệu mẫu nếu chưa có bài nộp
            sub_data = {
                "student_id": "SPTH_SV_2026_01",
                "student_name": "Trần Văn Bình",
                "task_title": "Tìm kiếm phần tử trong mảng số nguyên đã sắp xếp bị xoay vòng",
                "submitted_at": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
                "tests_passed_ratio": 1.0,
                "custom_edge_tests_created": 3,
                "edge_passed_ratio": 1.0,
                "execution_time_ms": 0.08,
                "self_edit_ratio": 0.98,
                "ai_similarity": 0.05,
                "code_tracing_passed": True,
                "affective_state": "ENGAGED_FLOW",
                "competency_tier": "EXPERT",
                "overall_score": 3.6,
                "rubric_scores": {"D1": 3.8, "D2": 3.5, "D3": 3.8, "D4": 3.6, "D5": 3.5, "D6": 3.5}
            }
        else:
            scores = json.loads(sub.rubric_scores or "{}")
            avg_score = sum(scores.values()) / max(len(scores), 1) if scores else 3.2
            sub_data = {
                "student_id": sub.student_id,
                "student_name": sub.student_name or sub.student_id,
                "task_title": sub.task_title or sub.task_id,
                "submitted_at": sub.created_at or datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
                "tests_passed_ratio": sub.test_cases_passed_ratio or 1.0,
                "custom_edge_tests_created": sub.custom_edge_tests_created or 0,
                "edge_passed_ratio": sub.edge_tests_passed_ratio or 0.0,
                "execution_time_ms": sub.execution_time_ms or 0.1,
                "self_edit_ratio": (sub.student_self_edit_ratio or 100.0) / 100.0,
                "ai_similarity": (sub.ai_similarity or 0.0) / 100.0,
                "code_tracing_passed": bool(sub.code_tracing_passed),
                "affective_state": sub.affective_state or "ENGAGED_FLOW",
                "competency_tier": sub.overall_competency_tier or "COMPETENT",
                "overall_score": avg_score,
                "rubric_scores": scores
            }

        pdf_bytes = generate_student_competency_pdf(sub_data)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"inline; filename=Bao_Cao_Nang_Luc_{sub_data['student_id']}.pdf"}
        )
    finally:
        db.close()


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
    <div class="hidden xl:flex items-center space-x-2 bg-slate-950/70 px-3 py-1.5 rounded-xl border border-slate-700/80 text-xs">
      <!-- Self Edit Ratio -->
      <div class="flex items-center gap-1.5 px-2 py-1 rounded bg-slate-800/80 border border-slate-700">
        <span class="text-slate-400">Tự gõ:</span>
        <strong id="hudSelfEdit" class="text-emerald-400 font-mono">100%</strong>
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
      <button onclick="openAiAssistantModal()" class="bg-indigo-600/30 hover:bg-indigo-600/50 text-indigo-300 border border-indigo-500/40 px-3 py-1.5 rounded-lg text-xs font-semibold transition flex items-center gap-1.5">
        <i class="fa-solid fa-robot text-indigo-400"></i> Hỏi AI Socratic
      </button>
      <div class="bg-slate-700/60 rounded-lg px-3 py-1.5 flex items-center gap-2 border border-slate-600 text-xs">
        <i class="fa-solid fa-user-graduate text-emerald-400"></i>
        <span>SV: <strong id="studentName">Trần Văn Bình</strong> (<span id="studentId" class="text-slate-300">SPTH_SV_2026_01</span>)</span>
      </div>
      <a href="/teacher" class="bg-slate-700 hover:bg-slate-600 text-slate-200 px-3 py-1.5 rounded-lg text-xs font-medium transition flex items-center gap-1.5 border border-slate-600">
        <i class="fa-solid fa-chalkboard-user text-amber-400"></i> Cổng Giảng viên HITL
      </a>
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
            <span class="text-[11px] text-slate-400 bg-slate-700 px-2 py-0.5 rounded">Tự gõ: <span id="selfEditRatio">100%</span></span>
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
          <button id="copyAiCodeBtn" onclick="copyAiCodeToEditor()" class="text-[11px] text-amber-400 hover:text-amber-300 font-semibold hidden flex items-center gap-1">
            <i class="fa-solid fa-paste"></i> Dán mã vào IDE
          </button>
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

      <div class="flex justify-end">
        <button onclick="closeRubricModal()" class="bg-slate-700 hover:bg-slate-600 text-white px-4 py-2 rounded-lg text-xs font-bold transition">
          Đóng
        </button>
      </div>
    </div>
  </div>

  <script>
    let editor;
    let currentTask = null;
    let customEdgeTests = [];
    
    // Telemetry variables
    let keystrokeCount = 0;
    let typedCharsCount = 0;
    let pasteCount = 0;
    let pastedSnippets = [];
    let debugStartTime = Date.now();
    let lastActivityTime = Date.now();
    let consecutiveErrors = 0;
    let runCount = 0;
    let codeTracingPassed = false;
    let currentChallenge = null;
    let cachedAiCode = "";

    window.onload = function() {
      editor = CodeMirror.fromTextArea(document.getElementById('codeEditor'), {
        mode: 'python',
        theme: 'monokai',
        lineNumbers: true,
        indentUnit: 4,
        matchBrackets: true,
        autoCloseBrackets: true
      });

      editor.on('change', function(cm, change) {
        lastActivityTime = Date.now();
        if (change.origin === 'paste') {
          const pastedText = change.text.join('\n');
          pasteCount += pastedText.length;
          pastedSnippets.push(pastedText);
        } else {
          keystrokeCount++;
          typedCharsCount += change.text.join('').length;
        }
        updateLocalTelemetryHUD();
      });

      // Start timers
      setInterval(updateDebugTimer, 1000);
      setInterval(syncTelemetryWithServer, 7000);

      fetchTasks();
    };

    function updateDebugTimer() {
      const elapsedSec = Math.floor((Date.now() - debugStartTime) / 1000);
      const mins = String(Math.floor(elapsedSec / 60)).padStart(2, '0');
      const secs = String(elapsedSec % 60).padStart(2, '0');
      document.getElementById('hudDebugTimer').innerText = `${mins}:${secs}`;
    }

    function updateLocalTelemetryHUD() {
      const total = typedCharsCount + pasteCount;
      const selfRatio = total > 0 ? Math.max(0, 1 - (pasteCount / Math.max(total, 1))) : 1.0;
      const selfPercent = Math.round(selfRatio * 100);
      document.getElementById('selfEditRatio').innerText = selfPercent + '%';
      document.getElementById('hudSelfEdit').innerText = selfPercent + '%';
      
      if (selfPercent < 15) {
        document.getElementById('hudSelfEdit').className = 'text-rose-400 font-mono font-bold';
      } else {
        document.getElementById('hudSelfEdit').className = 'text-emerald-400 font-mono';
      }
    }

    async function syncTelemetryWithServer() {
      if (!currentTask) return;
      const code = editor ? editor.getValue() : "";
      const debugSec = (Date.now() - debugStartTime) / 1000;
      const idleSec = (Date.now() - lastActivityTime) / 1000;

      const payload = {
        task_id: currentTask.id,
        current_code: code,
        keystrokes: keystrokeCount,
        typed_chars: typedCharsCount,
        pasted_chars: pasteCount,
        pasted_snippets: pastedSnippets,
        debug_duration_sec: debugSec,
        idle_hesitation_sec: idleSec,
        consecutive_errors: consecutiveErrors,
        run_count: runCount
      };

      try {
        const res = await fetch('/api/telemetry/analyze', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        
        // Update AI similarity
        const aiSimPercent = Math.round((data.ai_prompt_copy_paste_similarity || 0) * 100);
        const hudAiSim = document.getElementById('hudAiSim');
        hudAiSim.innerText = aiSimPercent + '%';
        if (aiSimPercent > 85) {
          hudAiSim.className = 'text-rose-400 font-mono font-bold animate-pulse';
        } else {
          hudAiSim.className = 'text-slate-300 font-mono';
        }

        // Update Affective state badge
        updateAffectiveBadge(data.affective_state);

        // Check if non-invasive affect intervention is needed
        if (data.affect_details && data.affect_details.should_intervene) {
          showAffectToast(data.pedagogical_empathy_scaffold);
        }
      } catch (e) {
        // Silent background sync error
      }
    }

    function updateAffectiveBadge(state) {
      const badge = document.getElementById('hudAffectBadge');
      const text = document.getElementById('hudAffectText');
      if (state === 'FRUSTRATED_STUCK') {
        badge.className = 'flex items-center gap-1.5 px-2.5 py-1 rounded bg-rose-500/20 text-rose-300 border border-rose-500/30 font-semibold';
        text.innerText = 'Nản chí (Frustrated)';
      } else if (state === 'CONFUSED_STRUGGLING') {
        badge.className = 'flex items-center gap-1.5 px-2.5 py-1 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 font-semibold';
        text.innerText = 'Bối rối (Confused)';
      } else {
        badge.className = 'flex items-center gap-1.5 px-2.5 py-1 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-semibold';
        text.innerText = 'Tập trung (Flow)';
      }
    }

    function showAffectToast(msg) {
      document.getElementById('affectToastMsg').innerText = msg;
      document.getElementById('affectAlertToast').classList.remove('hidden');
    }

    function dismissAffectToast() {
      document.getElementById('affectAlertToast').classList.add('hidden');
    }

    async function fetchTasks() {
      try {
        const res = await fetch('/api/tasks');
        const tasks = await res.json();
        const select = document.getElementById('taskSelect');
        select.innerHTML = '';
        tasks.forEach(t => {
          const opt = document.createElement('option');
          opt.value = t.id;
          opt.innerText = t.title;
          select.appendChild(opt);
        });
        if (tasks.length > 0) {
          loadTask(tasks[0].id);
        }
      } catch (e) {
        console.error(e);
      }
    }

    async function loadTask(taskId) {
      try {
        const res = await fetch('/api/tasks/' + taskId);
        currentTask = await res.json();
        document.getElementById('taskTitle').innerText = currentTask.title;
        document.getElementById('taskCategory').innerText = currentTask.category;
        document.getElementById('taskDifficulty').innerText = currentTask.difficulty;
        document.getElementById('taskDesc').innerText = currentTask.description;
        document.getElementById('taskInputFmt').innerText = currentTask.input_format;
        document.getElementById('taskOutputFmt').innerText = currentTask.output_format;
        document.getElementById('taskConstraints').innerText = currentTask.constraints;
        
        const hintsUl = document.getElementById('edgeHintsList');
        hintsUl.innerHTML = '';
        (currentTask.edge_case_hints || []).forEach(h => {
          const li = document.createElement('li');
          li.innerText = h;
          hintsUl.appendChild(li);
        });

        editor.setValue(currentTask.boilerplate_code);
        customEdgeTests = [];
        renderEdgeTestsTable();

        // Reset telemetry for new task
        debugStartTime = Date.now();
        lastActivityTime = Date.now();
        keystrokeCount = 0;
        typedCharsCount = 0;
        pasteCount = 0;
        pastedSnippets = [];
        consecutiveErrors = 0;
        codeTracingPassed = false;
        document.getElementById('tracingStatusBadge').classList.add('hidden');
        updateLocalTelemetryHUD();
      } catch (e) {
        console.error(e);
      }
    }

    function resetBoilerplate() {
      if (currentTask) {
        editor.setValue(currentTask.boilerplate_code);
      }
    }

    function addCustomEdgeTest() {
      const inVal = document.getElementById('edgeInput').value.trim();
      const expVal = document.getElementById('edgeExpected').value.trim();
      const descVal = document.getElementById('edgeDesc').value.trim();

      if (!inVal || !expVal) {
        alert('Vui lòng nhập cả tham số đầu vào và kết quả mong đợi!');
        return;
      }

      let parsedIn, parsedExp;
      try {
        parsedIn = JSON.parse(inVal);
      } catch (e) {
        parsedIn = inVal;
      }
      try {
        parsedExp = JSON.parse(expVal);
      } catch (e) {
        parsedExp = expVal;
      }

      customEdgeTests.push({
        input_args: parsedIn,
        expected_output: parsedExp,
        edge_description: descVal || 'Trường hợp biên tùy chỉnh'
      });

      document.getElementById('edgeInput').value = '';
      document.getElementById('edgeExpected').value = '';
      document.getElementById('edgeDesc').value = '';

      renderEdgeTestsTable();
    }

    function removeEdgeTest(index) {
      customEdgeTests.splice(index, 1);
      renderEdgeTestsTable();
    }

    function renderEdgeTestsTable() {
      const tbody = document.getElementById('edgeTestsTableBody');
      const countNum = document.getElementById('edgeCountNum');
      const badge = document.getElementById('edgeCountBadge');

      countNum.innerText = customEdgeTests.length;
      if (customEdgeTests.length >= 2) {
        badge.className = 'px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 flex items-center gap-1.5';
        badge.innerHTML = '<i class="fa-solid fa-circle-check"></i> Đạt chuẩn: ' + customEdgeTests.length + '/2 test biên';
      } else {
        badge.className = 'px-3 py-1 rounded-full text-xs font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30 flex items-center gap-1.5';
        badge.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i> Test Biên Đã Tạo: ' + customEdgeTests.length + '/2';
      }

      if (customEdgeTests.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="py-3 text-center text-slate-500 italic">Chưa có test case biên nào. Hãy nhấn thêm ở trên để đáp ứng chuẩn sư phạm!</td></tr>';
        return;
      }

      tbody.innerHTML = '';
      customEdgeTests.forEach((t, idx) => {
        const tr = document.createElement('tr');
        tr.className = 'border-b border-slate-700/60 hover:bg-slate-700/30';
        tr.innerHTML = `
          <td class="py-2 px-2 text-slate-400 font-mono">${idx + 1}</td>
          <td class="py-2 px-2 text-slate-200 font-mono text-[11px] max-w-[140px] truncate">${JSON.stringify(t.input_args)}</td>
          <td class="py-2 px-2 text-emerald-400 font-mono text-[11px] max-w-[80px] truncate">${JSON.stringify(t.expected_output)}</td>
          <td class="py-2 px-2 text-amber-300 text-[11px]"><span class="bg-amber-500/10 px-1.5 py-0.5 rounded border border-amber-500/20">${t.edge_description}</span></td>
          <td class="py-2 px-2 text-right">
            <button onclick="removeEdgeTest(${idx})" class="text-rose-400 hover:text-rose-300 text-xs"><i class="fa-solid fa-trash"></i></button>
          </td>
        `;
        tbody.appendChild(tr);
      });
    }

    async function runSandbox() {
      const code = editor.getValue();
      const resBox = document.getElementById('resultsCard');
      resBox.classList.remove('hidden');
      runCount++;

      const payload = {
        task_id: currentTask.id,
        code_snippet: code,
        custom_edge_tests: customEdgeTests
      };

      try {
        const res = await fetch('/api/sandbox/run-tests', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!data.success || data.test_cases_passed_ratio < 1.0) {
          consecutiveErrors++;
        } else {
          consecutiveErrors = 0;
        }
        renderResults(data);
      } catch (e) {
        consecutiveErrors++;
        alert('Lỗi kết nối Sandbox: ' + e);
      }
    }

    async function runSandboxOnlyEdges() {
      if (customEdgeTests.length === 0) {
        alert('Bạn chưa tạo test biên nào! Vui lòng thêm test biên trước.');
        return;
      }
      runSandbox();
    }

    async function submitSolution() {
      const code = editor.getValue();
      const debugSec = (Date.now() - debugStartTime) / 1000;
      const total = typedCharsCount + pasteCount;
      const selfRatio = total > 0 ? Math.max(0, 1 - (pasteCount / Math.max(total, 1))) : 1.0;

      const payload = {
        student_id: 'SPTH_SV_2026_01',
        student_name: 'Trần Văn Bình',
        task_id: currentTask.id,
        code_snippet: code,
        custom_edge_tests: customEdgeTests,
        student_self_edit_ratio: roundDec(selfRatio, 3),
        ai_similarity: 0.0,
        code_tracing_passed: codeTracingPassed,
        debug_duration_sec: debugSec,
        pasted_snippets: pastedSnippets,
        keystrokes: keystrokeCount,
        pasted_chars: pasteCount
      };

      try {
        const res = await fetch('/api/sandbox/submit', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        renderResults(data.execution);

        // CHECKLIST 2: PHÁT HIỆN LỆ THUỘC AI > 85% -> KÍCH HOẠT CODE TRACING MODAL
        if (data.status === 'code_tracing_required' || data.is_ai_dependency_triggered) {
          openTracingModal(data.code_tracing_challenge);
          return;
        }

        // CHECKLIST 3: KÍCH HOẠT BỔ SUNG ÍT NHẤT 2 EDGE TESTS
        if (data.is_edge_rule_triggered) {
          const edgeAlert = (data.pedagogical_rule_alerts || []).find(a => a.rule_id === 'RULE_MANDATORY_EDGE_CASE_TEST');
          document.getElementById('edgeModalMsg').innerText = edgeAlert ? edgeAlert.message : 'Yêu cầu tự thiết kế tối thiểu 2 test biên.';
          document.getElementById('modalMissingCount').innerText = edgeAlert ? edgeAlert.missing_count : (2 - customEdgeTests.length);
          document.getElementById('edgeRuleModal').classList.remove('hidden');
          return;
        }

        // Thành công: Hiển thị Rubric modal
        openRubricModal(data);
      } catch (e) {
        alert('Lỗi nộp bài: ' + e);
      }
    }

    function roundDec(num, dec) {
      return Math.round(num * Math.pow(10, dec)) / Math.pow(10, dec);
    }

    // CODE TRACING MODAL FUNCTIONS
    async function triggerTracingModalManual() {
      if (!currentTask) return;
      try {
        const res = await fetch('/api/code-tracing/challenge?task_id=' + currentTask.id);
        const challenge = await res.json();
        openTracingModal(challenge);
      } catch (e) {
        alert('Lỗi tải bài tập Code Tracing: ' + e);
      }
    }

    function openTracingModal(challenge) {
      currentChallenge = challenge;
      document.getElementById('tracingModalTitle').innerText = challenge.title || 'Thử thách Code Tracing (Mental Execution)';
      document.getElementById('tracingProblemContext').innerText = challenge.problem_context || '';
      document.getElementById('tracingDescription').innerText = challenge.description || '';

      const container = document.getElementById('tracingQuestionsContainer');
      container.innerHTML = '';

      (challenge.questions || []).forEach((q, idx) => {
        const div = document.createElement('div');
        div.className = 'bg-slate-900/90 p-3 rounded-xl border border-slate-700/80 space-y-2';
        div.innerHTML = `
          <p class="font-semibold text-slate-200">
            <span class="text-indigo-400 font-bold">Câu ${idx + 1}:</span> ${q.prompt}
          </p>
          <input type="text" id="trace_ans_${q.id}" placeholder="Nhập câu trả lời của bạn..." 
                 class="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-200 font-mono text-xs focus:outline-none focus:border-indigo-500">
        `;
        container.appendChild(div);
      });

      document.getElementById('tracingFeedbackArea').classList.add('hidden');
      document.getElementById('codeTracingModal').classList.remove('hidden');
    }

    function closeTracingModal() {
      document.getElementById('codeTracingModal').classList.add('hidden');
    }

    async function submitTracingAnswers() {
      if (!currentChallenge || !currentTask) return;
      const answers = {};
      (currentChallenge.questions || []).forEach(q => {
        const input = document.getElementById('trace_ans_' + q.id);
        answers[q.id] = input ? input.value.trim() : "";
      });

      const payload = {
        task_id: currentTask.id,
        challenge_id: currentChallenge.challenge_id,
        student_id: 'SPTH_SV_2026_01',
        answers: answers
      };

      try {
        const res = await fetch('/api/code-tracing/verify', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const result = await res.json();
        
        const fbArea = document.getElementById('tracingFeedbackArea');
        fbArea.classList.remove('hidden');

        if (result.passed) {
          codeTracingPassed = true;
          document.getElementById('tracingStatusBadge').classList.remove('hidden');
          fbArea.className = 'mt-3 p-3 rounded-xl text-xs bg-emerald-950/60 border border-emerald-700 text-emerald-200 space-y-2';
          fbArea.innerHTML = `
            <div class="font-bold flex items-center gap-1.5 text-emerald-300">
              <i class="fa-solid fa-circle-check text-base"></i> ${result.message}
            </div>
            <div class="text-[11px] text-emerald-400">Điểm: ${result.score_percent}% (${result.correct_count}/${result.total_questions} câu đúng)</div>
          `;
          setTimeout(() => {
            closeTracingModal();
            alert('✓ Bạn đã giải tỏa cảnh báo RULE_AI_DEPENDENCY_WARNING. Bây giờ có thể nhấn "Nộp Bài Đánh Giá Toàn Diện"!');
          }, 1800);
        } else {
          fbArea.className = 'mt-3 p-3 rounded-xl text-xs bg-rose-950/60 border border-rose-700 text-rose-200 space-y-2';
          let itemsHtml = (result.feedback_items || []).map(f => `
            <div class="border-t border-rose-800/60 pt-1 text-[11px]">
              <span class="${f.status === 'CORRECT' ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}">${f.status === 'CORRECT' ? '✓ Đúng' : '✗ Chưa chính xác'}:</span> 
              ${f.explanation || ''}
            </div>
          `).join('');
          fbArea.innerHTML = `
            <div class="font-bold flex items-center gap-1.5 text-rose-300">
              <i class="fa-solid fa-circle-xmark text-base"></i> ${result.message}
            </div>
            <div class="text-[11px]">Điểm: ${result.score_percent}% (${result.correct_count}/${result.total_questions} câu)</div>
            ${itemsHtml}
          `;
        }
      } catch (e) {
        alert('Lỗi thẩm định Tracing: ' + e);
      }
    }

    // AI ASSISTANT MODAL FUNCTIONS
    function openAiAssistantModal() {
      document.getElementById('aiAssistantModal').classList.remove('hidden');
      document.getElementById('aiPromptInput').focus();
    }

    function closeAiAssistantModal() {
      document.getElementById('aiAssistantModal').classList.add('hidden');
    }

    function setAiPromptPreset(text) {
      document.getElementById('aiPromptInput').value = text;
    }

    async function sendAiPrompt() {
      const prompt = document.getElementById('aiPromptInput').value.trim();
      if (!prompt || !currentTask) return;

      const payload = {
        task_id: currentTask.id,
        prompt_text: prompt,
        request_type: prompt.includes('code') ? 'request_code' : 'ask_hint'
      };

      try {
        const res = await fetch('/api/ai-assistant/prompt', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        
        const card = document.getElementById('aiResponseCard');
        card.classList.remove('hidden');
        document.getElementById('aiResponseText').innerText = data.message;

        const copyBtn = document.getElementById('copyAiCodeBtn');
        if (data.sample_reference_for_testing) {
          cachedAiCode = data.sample_reference_for_testing;
          copyBtn.classList.remove('hidden');
        } else {
          copyBtn.classList.add('hidden');
        }
      } catch (e) {
        alert('Lỗi kết nối AI: ' + e);
      }
    }

    function copyAiCodeToEditor() {
      if (cachedAiCode && editor) {
        editor.setValue(cachedAiCode);
        pasteCount += cachedAiCode.length;
        pastedSnippets.push(cachedAiCode);
        updateLocalTelemetryHUD();
        closeAiAssistantModal();
        alert('Đã dán code từ AI vào IDE! Hệ thống telemetry đã ghi nhận thao tác dán mã này.');
        syncTelemetryWithServer();
      }
    }

    function renderResults(data) {
      const resBox = document.getElementById('resultsCard');
      resBox.classList.remove('hidden');
      document.getElementById('metricsBadge').innerText = `Thời gian: ${data.execution_time_ms || 0}ms | Bộ nhớ: ${data.memory_kb || 0}KB`;

      const stdBox = document.getElementById('stdResultsBox');
      stdBox.innerHTML = '<div class="text-[11px] font-bold text-slate-400 mb-1">Bộ Test Case Chuẩn:</div>';
      (data.standard_results || []).forEach(r => {
        const div = document.createElement('div');
        div.className = `p-2 rounded text-xs flex items-center justify-between border ${r.passed ? 'bg-emerald-950/40 border-emerald-800/60 text-emerald-200' : 'bg-rose-950/40 border-rose-800/60 text-rose-200'}`;
        div.innerHTML = `
          <span>Test #${r.test_index}: In: <code class="text-slate-300 font-mono">${JSON.stringify(r.input_args)}</code> ➔ Exp: <code class="text-slate-300 font-mono">${JSON.stringify(r.expected_output)}</code></span>
          <span class="font-bold font-mono">${r.passed ? '✓ PASSED' : '✗ FAILED'} (${r.execution_time_ms}ms)</span>
        `;
        stdBox.appendChild(div);
      });

      const edgeBox = document.getElementById('edgeResultsBox');
      edgeBox.innerHTML = '<div class="text-[11px] font-bold text-amber-400 mb-1 mt-2">Bộ Test Biên Tự Tạo:</div>';
      if ((data.edge_results || []).length === 0) {
        edgeBox.innerHTML += '<div class="text-xs text-slate-500 italic p-2 bg-slate-900 rounded">Chưa có kết quả test biên nào.</div>';
      } else {
        data.edge_results.forEach(r => {
          const div = document.createElement('div');
          div.className = `p-2 rounded text-xs flex items-center justify-between border ${r.passed ? 'bg-emerald-950/40 border-emerald-800/60 text-emerald-200' : 'bg-rose-950/40 border-rose-800/60 text-rose-200'}`;
          div.innerHTML = `
            <span>[Edge] #${r.test_index} (${r.edge_description}): In: <code class="text-slate-300 font-mono">${JSON.stringify(r.input_args)}</code> ➔ Exp: <code class="text-slate-300 font-mono">${JSON.stringify(r.expected_output)}</code></span>
            <span class="font-bold font-mono">${r.passed ? '✓ PASSED' : '✗ FAILED'} (${r.execution_time_ms}ms)</span>
          `;
          edgeBox.appendChild(div);
        });
      }
    }

    function closeEdgeModal() {
      document.getElementById('edgeRuleModal').classList.add('hidden');
      document.getElementById('edgeInput').focus();
    }

    function openRubricModal(data) {
      const modal = document.getElementById('rubricResultModal');
      const assessment = data.rubric_assessment || {};
      const scores = assessment.domain_scores || {};

      document.getElementById('modalTierBadge').innerText = assessment.overall_tier || 'PROFICIENT';
      document.getElementById('modalStdPassed').innerText = `${data.execution.standard_tests_passed}/${data.execution.standard_tests_total} (${Math.round(data.execution.test_cases_passed_ratio * 100)}%)`;
      document.getElementById('modalEdgePassed').innerText = `${data.execution.edge_tests_passed}/${data.execution.edge_tests_total}`;

      const list = document.getElementById('domainScoresList');
      list.innerHTML = '';
      const domainNames = {
        D1: 'D1: Nhận diện & Ràng buộc biên',
        D2: 'D2: Tư duy Thuật toán O(n)',
        D3: 'D3: Clean Code & Chuẩn hóa',
        D4: 'D4: Kiểm thử Biên & Tracing',
        D5: 'D5: Tối ưu hóa Lời giải',
        D6: 'D6: Sử dụng AI Liêm chính'
      };

      for (let k in scores) {
        const val = scores[k];
        const row = document.createElement('div');
        row.className = 'flex items-center justify-between text-xs py-1 border-b border-slate-800';
        row.innerHTML = `
          <span class="text-slate-300">${domainNames[k] || k}</span>
          <span class="font-mono font-bold ${val >= 3.0 ? 'text-emerald-400' : (val >= 2.0 ? 'text-amber-400' : 'text-rose-400')}">${val} / 4.0</span>
        `;
        list.appendChild(row);
      }

      modal.classList.remove('hidden');
    }

    function closeRubricModal() {
      document.getElementById('rubricResultModal').classList.add('hidden');
    }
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
        <p class="text-xs text-slate-400">NCS Nguyễn Trọng Nhân • Đánh giá Năng lực Lập trình trong Bối cảnh AI</p>
      </div>
    </div>
    <div class="flex items-center gap-3">
      <a href="/api/teacher/export-spss" class="bg-emerald-600 hover:bg-emerald-500 text-white px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center gap-1.5 shadow">
        <i class="fa-solid fa-file-csv"></i> Xuất Dữ liệu SPSS/SmartPLS (.csv)
      </a>
      <a href="/" class="bg-slate-700 hover:bg-slate-600 text-slate-200 px-3 py-1.5 rounded-lg text-xs font-medium transition flex items-center gap-1.5 border border-slate-600">
        <i class="fa-solid fa-code"></i> Trở về Web IDE
      </a>
    </div>
  </header>

  <main class="flex-1 p-6 space-y-6 max-w-7xl mx-auto w-full">
    <!-- Stat Cards Grid -->
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4">
        <span class="text-xs text-slate-400">Tổng lượt nộp bài</span>
        <p id="statTotalSubs" class="text-2xl font-bold text-white mt-1">0</p>
      </div>
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4">
        <span class="text-xs text-slate-400">Nhắc bổ sung Test Biên</span>
        <p id="statEdgeAlerts" class="text-2xl font-bold text-amber-400 mt-1">0</p>
      </div>
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4">
        <span class="text-xs text-slate-400">Cảnh báo Lệ thuộc AI (>85%)</span>
        <p id="statAiDepAlerts" class="text-2xl font-bold text-rose-400 mt-1">0</p>
      </div>
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4">
        <span class="text-xs text-slate-400">Code Tracing Hoàn thành</span>
        <p id="statTracingCompleted" class="text-2xl font-bold text-emerald-400 mt-1">0</p>
      </div>
      <div class="bg-slate-800 border border-slate-700 rounded-xl p-4">
        <span class="text-xs text-slate-400">Tương đồng AI bình quân</span>
        <p id="statAvgAiSim" class="text-2xl font-bold text-indigo-400 mt-1">0%</p>
      </div>
    </div>

    <!-- Table Card -->
    <div class="bg-slate-800 border border-slate-700 rounded-xl p-5 shadow-sm">
      <h2 class="text-sm font-bold text-white mb-3 flex items-center gap-2">
        <i class="fa-solid fa-clock-rotate-left text-indigo-400"></i> Nhật ký Nộp bài Thực nghiệm, Telemetry AI & Cảm xúc (Affect)
      </h2>
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs border-collapse">
          <thead>
            <tr class="border-b border-slate-700 text-slate-400 text-[11px]">
              <th class="py-2 px-3">Mã SV</th>
              <th class="py-2 px-3">Họ và Tên</th>
              <th class="py-2 px-3">Bài toán</th>
              <th class="py-2 px-3">Test chuẩn</th>
              <th class="py-2 px-3">Test Biên</th>
              <th class="py-2 px-3">AI Sim</th>
              <th class="py-2 px-3">Tự gõ</th>
              <th class="py-2 px-3">Code Tracing</th>
              <th class="py-2 px-3">Cảm xúc</th>
              <th class="py-2 px-3">Rubric</th>
              <th class="py-2 px-3">Thời gian</th>
            </tr>
          </thead>
          <tbody id="subsTableBody">
            <!-- Populated by JS -->
          </tbody>
        </table>
      </div>
    </div>
  </main>

  <script>
    async function loadStats() {
      try {
        const res = await fetch('/api/teacher/summary');
        const data = await res.json();
        document.getElementById('statTotalSubs').innerText = data.total_submissions;
        document.getElementById('statEdgeAlerts').innerText = data.edge_rule_triggers_count;
        document.getElementById('statAiDepAlerts').innerText = data.ai_dependency_alerts_count || 0;
        document.getElementById('statTracingCompleted').innerText = data.code_tracing_passed_count || 0;
        document.getElementById('statAvgAiSim').innerText = (data.average_ai_similarity_percent || 0) + '%';

        const tbody = document.getElementById('subsTableBody');
        tbody.innerHTML = '';
        if (data.recent_submissions.length === 0) {
          tbody.innerHTML = '<tr><td colspan="11" class="text-center py-4 text-slate-500 italic">Chưa có lượt nộp bài nào.</td></tr>';
          return;
        }

        data.recent_submissions.forEach(s => {
          const tr = document.createElement('tr');
          tr.className = 'border-b border-slate-700/60 hover:bg-slate-700/30';
          
          let affectBadge = '<span class="px-2 py-0.5 rounded text-[10px] bg-emerald-500/20 text-emerald-300 font-bold">Flow</span>';
          if (s.affective_state === 'FRUSTRATED_STUCK') {
            affectBadge = '<span class="px-2 py-0.5 rounded text-[10px] bg-rose-500/20 text-rose-300 font-bold">Nản chí</span>';
          } else if (s.affective_state === 'CONFUSED_STRUGGLING') {
            affectBadge = '<span class="px-2 py-0.5 rounded text-[10px] bg-amber-500/20 text-amber-300 font-bold">Bối rối</span>';
          }

          tr.innerHTML = `
            <td class="py-2.5 px-3 font-mono text-slate-300">${s.student_id}</td>
            <td class="py-2.5 px-3 font-medium text-white">${s.student_name}</td>
            <td class="py-2.5 px-3 text-slate-300 max-w-[160px] truncate">${s.task_title}</td>
            <td class="py-2.5 px-3 font-mono ${s.test_cases_passed_ratio >= 1.0 ? 'text-emerald-400' : 'text-amber-400'}">${Math.round(s.test_cases_passed_ratio * 100)}%</td>
            <td class="py-2.5 px-3 font-mono font-bold ${s.custom_edge_tests_created >= 2 ? 'text-emerald-400' : 'text-rose-400'}">${s.custom_edge_tests_created}</td>
            <td class="py-2.5 px-3 font-mono ${s.ai_similarity > 85 ? 'text-rose-400 font-bold' : 'text-slate-400'}">${s.ai_similarity}%</td>
            <td class="py-2.5 px-3 font-mono ${s.student_self_edit_ratio < 15 ? 'text-rose-400 font-bold' : 'text-emerald-400'}">${s.student_self_edit_ratio}%</td>
            <td class="py-2.5 px-3">${s.code_tracing_passed ? '<span class="px-1.5 py-0.5 rounded text-[10px] bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-bold">✓ ĐẠT</span>' : '<span class="text-slate-500 text-[11px]">-</span>'}</td>
            <td class="py-2.5 px-3">${affectBadge}</td>
            <td class="py-2.5 px-3"><span class="px-2 py-0.5 rounded text-[10px] bg-indigo-500/20 text-indigo-300 font-bold">${s.tier}</span></td>
            <td class="py-2.5 px-3 text-slate-400 font-mono text-[11px]">${s.created_at}</td>
          `;
          tbody.appendChild(tr);
        });
      } catch (e) {
        console.error(e);
      }
    }
    loadStats();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
@app.get("/ide", response_class=HTMLResponse)
def get_ide_page():
    return HTMLResponse(content=HTML_TEMPLATE, status_code=200)


@app.get("/teacher", response_class=HTMLResponse)
def get_teacher_page():
    return HTMLResponse(content=TEACHER_HTML_TEMPLATE, status_code=200)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
