# -*- coding: utf-8 -*-
"""
COMPREHENSIVE TEST SUITE FOR PROG EVAL AGENT
Kiểm thử tự động toàn diện:
1. Web IDE nộp bài lập trình cho SV Sư phạm Tin học
2. Sandbox chạy tự động bộ test case chuẩn & đếm số custom_edge_tests_created
3. Kích hoạt thông báo yêu cầu bổ sung ít nhất 2 edge tests khi chưa tự viết test biên (RULE_MANDATORY_EDGE_CASE_TEST)
NCS Nguyễn Trọng Nhân
"""

import os
import sys
import json
import unittest

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from fastapi.testclient import TestClient
from packages.eval_engine.database import SessionLocal, init_db, ProgrammingTask, Submission, CodeTracingLog, AffectiveLog
from packages.eval_engine.code_sandbox import ProgrammingCodeSandbox
from packages.eval_engine.edge_case_analyzer import EdgeCaseAnalyzer
from packages.eval_engine.pedagogical_guard import PedagogicalRuleGuard
from packages.eval_engine.rubric_evaluator import RubricEvaluator
from packages.eval_engine.db_seeder import seed_database
from packages.eval_engine.ai_dependency_detector import AIDependencyDetector
from packages.eval_engine.code_tracing_engine import CodeTracingEngine
from run_prog_eval_app import app


class TestProgEvalSystem(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        init_db()
        seed_database()
        cls.client = TestClient(app)
        cls.sandbox = ProgrammingCodeSandbox(timeout_seconds=3.0)

    # ==========================================================================
    # CHECKLIST 1: WEB IDE NỘP BÀI LẬP TRÌNH CHO SINH VIÊN SƯ PHẠM TIN HỌC
    # ==========================================================================
    def test_01_web_ide_pages_and_tasks(self):
        print("\n--- [TEST 1] Kiểm tra Giao diện Web IDE & Danh mục Bài toán ---")
        # 1. Kiểm tra trang IDE
        res_ide = self.client.get("/")
        self.assertEqual(res_ide.status_code, 200)
        self.assertIn("Python 3.11 Web IDE", res_ide.text)
        self.assertIn("prog_eval_agent", res_ide.text)
        self.assertIn("PROG-COMP-AI-SPTH-2026", res_ide.text)
        self.assertIn("Bộ Test Biên Tự Tạo", res_ide.text)
        print("  ✓ Trang Web IDE tải thành công với đầy đủ các thành phần giao diện.")

        # 2. Kiểm tra Cổng Giảng viên
        res_teacher = self.client.get("/teacher")
        self.assertEqual(res_teacher.status_code, 200)
        self.assertIn("Cổng Giảng viên Sư phạm", res_teacher.text)
        print("  ✓ Cổng Giảng viên HITL tải thành công.")

        # 3. Kiểm tra API Tasks
        res_tasks = self.client.get("/api/tasks")
        self.assertEqual(res_tasks.status_code, 200)
        tasks = res_tasks.json()
        self.assertGreaterEqual(len(tasks), 2)
        task1 = next(t for t in tasks if t["id"] == "TASK_ALGO_BINARY_SEARCH_ROTATED")
        self.assertIn("search", task1["function_name"])
        self.assertGreaterEqual(task1["standard_tests_count"], 4)
        print(f"  ✓ API /api/tasks trả về {len(tasks)} bài toán chuẩn: {task1['title'][:50]}...")

    # ==========================================================================
    # CHECKLIST 2: SANDBOX CHẠY TEST CHUẨN & ĐẾM custom_edge_tests_created
    # ==========================================================================
    def test_02_sandbox_standard_tests_execution(self):
        print("\n--- [TEST 2] Kiểm thử Sandbox chạy bộ test case chuẩn & an toàn AST ---")
        code_correct = """def search(nums, target):
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = (left + right) // 2
        if nums[mid] == target:
            return mid
        if nums[left] <= nums[mid]:
            if nums[left] <= target < nums[mid]:
                right = mid - 1
            else:
                left = mid + 1
        else:
            if nums[mid] < target <= nums[right]:
                left = mid + 1
            else:
                right = mid - 1
    return -1
"""
        std_tests = [
            {"input_args": {"nums": [4, 5, 6, 7, 0, 1, 2], "target": 0}, "expected_output": 4},
            {"input_args": {"nums": [4, 5, 6, 7, 0, 1, 2], "target": 3}, "expected_output": -1},
            {"input_args": {"nums": [1], "target": 0}, "expected_output": -1},
            {"input_args": {"nums": [6, 7, 1, 2, 3, 4, 5], "target": 7}, "expected_output": 1}
        ]

        res = self.sandbox.execute_and_test(code_correct, std_tests, [], "search")
        self.assertTrue(res["success"])
        self.assertEqual(res["standard_tests_passed"], 4)
        self.assertEqual(res["test_cases_passed_ratio"], 1.0)
        self.assertGreater(res["execution_time_ms"], 0)
        print(f"  ✓ Sandbox chạy đúng 4/4 test chuẩn (Pass ratio: {res['test_cases_passed_ratio'] * 100}%, Thời gian: {res['execution_time_ms']}ms).")

    def test_03_sandbox_security_and_timeout(self):
        print("\n--- [TEST 3] Kiểm tra Sandbox chặn mã độc AST & chống vòng lặp vô tận ---")
        # Chặn import os
        malicious_code = "import os\ndef search(nums, target):\n    return 0"
        res_sec = self.sandbox.execute_and_test(malicious_code, [], [], "search")
        self.assertFalse(res_sec["success"])
        self.assertIn("bảo mật", res_sec["message"])
        print(f"  ✓ Sandbox chặn import nguy hiểm thành công: {res_sec['message']}")

        # Chặn gọi input()
        input_code = "def search(nums, target):\n    x = input()\n    return 0"
        res_inp = self.sandbox.execute_and_test(input_code, [], [], "search")
        self.assertFalse(res_inp["success"])
        self.assertIn("input()", res_inp["message"])
        print(f"  ✓ Sandbox phát hiện và hướng dẫn thay thế input() bằng function call.")

        # Chống vòng lặp vô tận (Timeout)
        infinite_loop = "def search(nums, target):\n    while True:\n        pass\n    return -1"
        res_timeout = self.sandbox.execute_and_test(infinite_loop, [{"input_args": {"nums": [1], "target": 1}, "expected_output": 0}], [], "search")
        self.assertFalse(res_timeout["success"])
        self.assertEqual(res_timeout["error_type"], "TimeoutExpired")
        print("  ✓ Sandbox xử lý ngắt Timeout 3.0s thành công đối với vòng lặp vô tận.")

    def test_04_custom_edge_tests_counting_and_analysis(self):
        print("\n--- [TEST 4] Kiểm thử đếm số custom_edge_tests_created và phân loại biên ---")
        custom_edges = [
            {
                "input_args": {"nums": [], "target": 5},
                "expected_output": -1,
                "edge_description": "Mảng rỗng"
            },
            {
                "input_args": {"nums": [5], "target": 5},
                "expected_output": 0,
                "edge_description": "Mảng 1 phần tử trùng target"
            },
            {
                "input_args": {"nums": [-5, -2, -1, -9], "target": -2},
                "expected_output": 1,
                "edge_description": "Tập giá trị số âm"
            }
        ]

        analysis = EdgeCaseAnalyzer.analyze_submission_edge_cases(custom_edges)
        self.assertEqual(analysis["custom_edge_tests_created"], 3)
        self.assertTrue(analysis["has_sufficient_edges"])
        self.assertIn("EMPTY_CONTAINER", analysis["categories_covered"])
        self.assertIn("SINGLE_ELEMENT", analysis["categories_covered"])
        self.assertIn("NEGATIVE_VALUES", analysis["categories_covered"])
        print(f"  ✓ Đếm chính xác custom_edge_tests_created = {analysis['custom_edge_tests_created']}.")
        print(f"  ✓ Nhận diện các loại biên: {analysis['categories_covered']}.")

    # ==========================================================================
    # CHECKLIST 3: KÍCH HOẠT THÔNG BÁO YÊU CẦU BỔ SUNG ÍT NHẤT 2 EDGE TESTS
    # ==========================================================================
    def test_05_rule_mandatory_edge_case_triggered_when_zero_edges(self):
        print("\n--- [TEST 5] Kiểm thử KÍCH HOẠT cảnh báo khi Pass test chuẩn nhưng KHÔNG CÓ test biên (0 edge tests) ---")
        code_correct = """def search(nums, target):
    for i, num in enumerate(nums):
        if num == target:
            return i
    return -1
"""
        payload = {
            "student_id": "SPTH_SV_2026_01",
            "student_name": "Trần Văn Bình",
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "code_snippet": code_correct,
            "custom_edge_tests": [],  # KHÔNG CÓ TEST BIÊN NÀO!
            "student_self_edit_ratio": 0.95,
            "ai_similarity": 0.1
        }

        res = self.client.post("/api/sandbox/submit", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        self.assertEqual(data["status"], "edge_case_required")
        self.assertTrue(data["is_edge_rule_triggered"])
        self.assertEqual(data["execution"]["test_cases_passed_ratio"], 1.0)
        self.assertEqual(data["edge_analysis"]["custom_edge_tests_created"], 0)

        # Kiểm tra alert RULE_MANDATORY_EDGE_CASE_TEST
        alerts = data["pedagogical_rule_alerts"]
        edge_alert = next((a for a in alerts if a["rule_id"] == "RULE_MANDATORY_EDGE_CASE_TEST"), None)
        self.assertIsNotNone(edge_alert)
        self.assertEqual(edge_alert["severity"], "MEDIUM")
        self.assertEqual(edge_alert["intervention"], "PROMPT_EDGE_CASE_CREATION")
        self.assertIn("tối thiểu 2 test biên", edge_alert["message"])
        self.assertEqual(edge_alert["missing_count"], 2)
        print(f"  ✓ Đã kích hoạt chính xác RULE_MANDATORY_EDGE_CASE_TEST:")
        print(f"    - Message: {edge_alert['message']}")
        print(f"    - Status: {data['status']} | Missing: {edge_alert['missing_count']} test cases.")

    def test_06_rule_mandatory_edge_case_triggered_when_one_edge(self):
        print("\n--- [TEST 6] Kiểm thử KÍCH HOẠT cảnh báo khi chỉ mới tạo 1 test biên (cần >= 2) ---")
        code_correct = """def search(nums, target):
    for i, num in enumerate(nums):
        if num == target:
            return i
    return -1
"""
        payload = {
            "student_id": "SPTH_SV_2026_01",
            "student_name": "Trần Văn Bình",
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "code_snippet": code_correct,
            "custom_edge_tests": [
                {
                    "input_args": {"nums": [], "target": 5},
                    "expected_output": -1,
                    "edge_description": "Mảng rỗng"
                }
            ],
            "student_self_edit_ratio": 0.95,
            "ai_similarity": 0.1
        }

        res = self.client.post("/api/sandbox/submit", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        self.assertTrue(data["is_edge_rule_triggered"])
        alerts = data["pedagogical_rule_alerts"]
        edge_alert = next((a for a in alerts if a["rule_id"] == "RULE_MANDATORY_EDGE_CASE_TEST"), None)
        self.assertIsNotNone(edge_alert)
        self.assertEqual(edge_alert["missing_count"], 1)
        print(f"  ✓ Cảnh báo yêu cầu bổ sung thêm {edge_alert['missing_count']} test biên nữa.")

    def test_07_rule_cleared_when_two_edges_provided(self):
        print("\n--- [TEST 7] Kiểm thử HOÀN THÀNH ĐẠT CHUẨN khi sinh viên tự tạo đủ 2 test biên ---")
        code_correct = """def search(nums, target):
    for i, num in enumerate(nums):
        if num == target:
            return i
    return -1
"""
        payload = {
            "student_id": "SPTH_SV_2026_01",
            "student_name": "Trần Văn Bình",
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "code_snippet": code_correct,
            "custom_edge_tests": [
                {
                    "input_args": {"nums": [], "target": 5},
                    "expected_output": -1,
                    "edge_description": "Mảng rỗng"
                },
                {
                    "input_args": {"nums": [5], "target": 5},
                    "expected_output": 0,
                    "edge_description": "Mảng 1 phần tử"
                }
            ],
            "student_self_edit_ratio": 0.95,
            "ai_similarity": 0.1
        }

        res = self.client.post("/api/sandbox/submit", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        # Không còn bị kích hoạt cảnh báo thiếu test biên
        self.assertFalse(data["is_edge_rule_triggered"])
        self.assertEqual(data["status"], "passed_mastery")
        self.assertGreaterEqual(data["edge_analysis"]["custom_edge_tests_created"], 2)

        # Rubric D4 (Kiểm thử biên) đạt mức cao (>= 3.0)
        rubric = data["rubric_assessment"]
        self.assertGreaterEqual(rubric["domain_scores"]["D4"], 3.0)
        print(f"  ✓ Đã vượt qua kiểm định: Status = {data['status']}")
        print(f"  ✓ Điểm kiểm thử biên D4: {rubric['domain_scores']['D4']}/4.0 (Đạt chuẩn Sư phạm Tin học)")
        print(f"  ✓ Khung năng lực tổng thể: {rubric['overall_tier']} (Điểm TB: {rubric['overall_mean']})")

    def test_08_teacher_summary_and_spss_export(self):
        print("\n--- [TEST 8] Kiểm thử Cổng Giảng viên & Xuất Dữ liệu Thực nghiệm SPSS ---")
        res_summary = self.client.get("/api/teacher/summary")
        self.assertEqual(res_summary.status_code, 200)
        summary = res_summary.json()
        self.assertGreater(summary["total_submissions"], 0)
        self.assertGreater(summary["edge_rule_triggers_count"], 0)
        print(f"  ✓ Thống kê Giảng viên: Tổng {summary['total_submissions']} lượt nộp, {summary['edge_rule_triggers_count']} lần nhắc test biên.")

        res_spss = self.client.get("/api/teacher/export-spss")
        self.assertEqual(res_spss.status_code, 200)
        self.assertIn("Student_ID,Student_Name,Task_ID", res_spss.text)
        self.assertIn("Custom_Edge_Tests_Created", res_spss.text)
        print("  ✓ Xuất khẩu tập dữ liệu SPSS/SmartPLS thành công (chuẩn CSV nghiên cứu).")

    # ==========================================================================
    # CHECKLIST 1: THEO DÕI TELEMETRY GÕ/DÁN CODE, TÍNH self_edit_ratio & ai_similarity
    # ==========================================================================
    def test_09_telemetry_self_edit_and_ai_similarity(self):
        print("\n--- [TEST 9] Kiểm thử Telemetry: Tính student_self_edit_ratio & ai_similarity ---")
        
        # 1. Trường hợp sinh viên tự gõ 100% (không paste)
        self_edit_pure = AIDependencyDetector.calculate_self_edit_ratio(
            keystrokes=180,
            pasted_chars=0,
            total_code_length=150,
            typed_chars=150
        )
        self.assertEqual(self_edit_pure, 1.0)
        print(f"  ✓ Sinh viên tự gõ hoàn toàn: student_self_edit_ratio = {self_edit_pure * 100}%")

        # 2. Trường hợp copy-paste nguyên khối code AI 300 ký tự và chỉ gõ thêm 5 phím
        self_edit_pasted = AIDependencyDetector.calculate_self_edit_ratio(
            keystrokes=6,
            pasted_chars=320,
            total_code_length=325,
            typed_chars=5
        )
        self.assertLess(self_edit_pasted, 0.15)
        print(f"  ✓ Sinh viên paste nguyên code AI: student_self_edit_ratio = {self_edit_pasted * 100}% (< 15%)")

        # 3. Tính toán ai_prompt_copy_paste_similarity
        ai_ref_code = """def search(nums, target):
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = (left + right) // 2
        if nums[mid] == target:
            return mid
        if nums[left] <= nums[mid]:
            if nums[left] <= target < nums[mid]:
                right = mid - 1
            else:
                left = mid + 1
        else:
            if nums[mid] < target <= nums[right]:
                left = mid + 1
            else:
                right = mid - 1
    return -1
"""
        # Code sinh viên paste y hệt AI
        student_paste_code = ai_ref_code
        sim_exact = AIDependencyDetector.calculate_ai_similarity(student_paste_code, reference_solutions=[ai_ref_code])
        self.assertGreater(sim_exact, 0.95)
        print(f"  ✓ Độ tương đồng khi paste y hệt: ai_prompt_copy_paste_similarity = {sim_exact * 100}% (> 95%)")

        # Code sinh viên tự viết khác biệt (thuật toán tuần tự)
        student_diff_code = """def search(nums, target):
    for idx in range(len(nums)):
        if nums[idx] == target:
            return idx
    return -1
"""
        sim_diff = AIDependencyDetector.calculate_ai_similarity(student_diff_code, reference_solutions=[ai_ref_code])
        self.assertLess(sim_diff, 0.65)
        print(f"  ✓ Độ tương đồng khi tự viết cách giải khác: ai_prompt_copy_paste_similarity = {sim_diff * 100}% (< 65%)")

        # 4. Kiểm thử API endpoint /api/telemetry/analyze
        tel_payload = {
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "current_code": ai_ref_code,
            "keystrokes": 5,
            "pasted_chars": len(ai_ref_code),
            "pasted_snippets": [ai_ref_code],
            "debug_duration_sec": 30.0,
            "idle_hesitation_sec": 5.0,
            "consecutive_errors": 0
        }
        res_tel = self.client.post("/api/telemetry/analyze", json=tel_payload)
        self.assertEqual(res_tel.status_code, 200)
        tel_data = res_tel.json()
        self.assertTrue(tel_data["is_ai_dependency_warning"])
        self.assertGreater(tel_data["ai_prompt_copy_paste_similarity"], 0.85)
        self.assertLess(tel_data["student_self_edit_ratio"], 0.15)
        print(f"  ✓ API /api/telemetry/analyze phát hiện vi phạm: AI Sim = {tel_data['ai_prompt_copy_paste_similarity'] * 100}%, Self Edit = {tel_data['student_self_edit_ratio'] * 100}%.")

    # ==========================================================================
    # CHECKLIST 2: KÍCH HOẠT BÀI TẬP CODE TRACING KHI AI SIMILARITY > 0.85
    # ==========================================================================
    def test_10_rule_ai_dependency_triggers_code_tracing(self):
        print("\n--- [TEST 10] Kiểm thử KÍCH HOẠT bài tập Code Tracing khi copy-paste AI > 85% ---")
        
        ai_code = """def search(nums, target):
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = (left + right) // 2
        if nums[mid] == target:
            return mid
        if nums[left] <= nums[mid]:
            if nums[left] <= target < nums[mid]:
                right = mid - 1
            else:
                left = mid + 1
        else:
            if nums[mid] < target <= nums[right]:
                left = mid + 1
            else:
                right = mid - 1
    return -1
"""
        # Sinh viên nộp bài đủ 2 test biên nhưng copy code AI (sim > 0.85 & self_edit < 0.15)
        payload = {
            "student_id": "SPTH_SV_2026_02",
            "student_name": "Lê Thị Hồng",
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "code_snippet": ai_code,
            "custom_edge_tests": [
                {"input_args": {"nums": [], "target": 5}, "expected_output": -1, "edge_description": "Mảng rỗng"},
                {"input_args": {"nums": [5], "target": 5}, "expected_output": 0, "edge_description": "1 phần tử"}
            ],
            "student_self_edit_ratio": 0.08,  # < 0.15
            "ai_similarity": 0.94,            # > 0.85
            "code_tracing_passed": False      # Chưa hoàn thành tracing
        }

        res = self.client.post("/api/sandbox/submit", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        # Phải bị chặn nộp bài và chuyển trạng thái sang code_tracing_required
        self.assertEqual(data["status"], "code_tracing_required")
        self.assertTrue(data["is_ai_dependency_triggered"])
        self.assertIsNotNone(data["code_tracing_challenge"])
        
        challenge = data["code_tracing_challenge"]
        self.assertEqual(challenge["challenge_id"], "TRACE_ROTATED_BS_01")
        self.assertGreaterEqual(challenge["total_questions"], 3)
        
        # Kiểm tra alert trong danh sách cảnh báo sư phạm
        alerts = data["pedagogical_rule_alerts"]
        ai_alert = next((a for a in alerts if a["rule_id"] == "RULE_AI_DEPENDENCY_WARNING"), None)
        self.assertIsNotNone(ai_alert)
        self.assertEqual(ai_alert["severity"], "HIGH")
        self.assertEqual(ai_alert["intervention"], "TRIGGER_CODE_TRACING_CHALLENGE")
        self.assertEqual(ai_alert["status"], "ACTIVE_BLOCKING")
        self.assertIn("Cảnh báo phụ thuộc AI", ai_alert["message"])
        print(f"  ✓ Hệ thống chặn nộp bài thành công (status: {data['status']}).")
        print(f"  ✓ Đã sinh thử thách Code Tracing: '{challenge['title']}' ({challenge['total_questions']} câu hỏi).")

    def test_11_code_tracing_verification_and_unlock(self):
        print("\n--- [TEST 11] Kiểm thử Thẩm định Lời giải Code Tracing & Mở khóa Nộp bài ---")
        
        # 1. Sinh viên trả lời sai
        wrong_answers = {
            "q1_mid": "5",          # Sai (đúng là 3)
            "q2_num_mid": "0",      # Sai (đúng là 7)
            "q3_branch": "False",   # Sai (đúng là True)
            "q4_next_left": "0"     # Sai (đúng là 4)
        }
        verify_wrong_res = self.client.post("/api/code-tracing/verify", json={
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "challenge_id": "TRACE_ROTATED_BS_01",
            "student_id": "SPTH_SV_2026_02",
            "answers": wrong_answers
        })
        self.assertEqual(verify_wrong_res.status_code, 200)
        wrong_data = verify_wrong_res.json()
        self.assertFalse(wrong_data["passed"])
        self.assertEqual(wrong_data["correct_count"], 0)
        print(f"  ✓ Trả lời sai bị từ chối chính xác: Score = {wrong_data['score_percent']}%, Passed = {wrong_data['passed']}.")

        # 2. Sinh viên trả lời đúng (Mental Execution chuẩn)
        correct_answers = {
            "q1_mid": "3",
            "q2_num_mid": "7",
            "q3_branch": "True",
            "q4_next_left": "4"
        }
        verify_correct_res = self.client.post("/api/code-tracing/verify", json={
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "challenge_id": "TRACE_ROTATED_BS_01",
            "student_id": "SPTH_SV_2026_02",
            "answers": correct_answers
        })
        self.assertEqual(verify_correct_res.status_code, 200)
        correct_data = verify_correct_res.json()
        self.assertTrue(correct_data["passed"])
        self.assertEqual(correct_data["correct_count"], 4)
        self.assertEqual(correct_data["score_percent"], 100.0)
        print(f"  ✓ Trả lời đúng 4/4 câu Mental Execution: Score = 100%, Passed = True.")

        # 3. Nộp bài lại với cờ code_tracing_passed = True
        ai_code = """def search(nums, target):
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = (left + right) // 2
        if nums[mid] == target:
            return mid
        if nums[left] <= nums[mid]:
            if nums[left] <= target < nums[mid]:
                right = mid - 1
            else:
                left = mid + 1
        else:
            if nums[mid] < target <= nums[right]:
                left = mid + 1
            else:
                right = mid - 1
    return -1
"""
        payload_retry = {
            "student_id": "SPTH_SV_2026_02",
            "student_name": "Lê Thị Hồng",
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "code_snippet": ai_code,
            "custom_edge_tests": [
                {"input_args": {"nums": [], "target": 5}, "expected_output": -1, "edge_description": "Mảng rỗng"},
                {"input_args": {"nums": [5], "target": 5}, "expected_output": 0, "edge_description": "1 phần tử"}
            ],
            "student_self_edit_ratio": 0.08,
            "ai_similarity": 0.94,
            "code_tracing_passed": True,  # ĐÃ HOÀN THÀNH VÀ ĐẠT TRACING!
            "code_tracing_challenge_id": "TRACE_ROTATED_BS_01"
        }

        res_retry = self.client.post("/api/sandbox/submit", json=payload_retry)
        self.assertEqual(res_retry.status_code, 200)
        data_retry = res_retry.json()

        # Không còn bị chặn! Status trở thành passed_mastery
        self.assertEqual(data_retry["status"], "passed_mastery")
        self.assertFalse(data_retry["is_ai_dependency_triggered"])
        
        # Điểm Rubric D6 (AI Liêm chính) được bảo lưu mức 3.0 (thay vì bị tụt xuống 1.0)
        rubric = data_retry["rubric_assessment"]
        self.assertGreaterEqual(rubric["domain_scores"]["D6"], 3.0)
        print(f"  ✓ Sau khi qua Code Tracing: Nộp bài thành công (Status: {data_retry['status']}).")
        print(f"  ✓ Điểm Rubric D6 được phục hồi: {rubric['domain_scores']['D6']}/4.0 (Đã chứng minh hiểu mã).")

    # ==========================================================================
    # CHECKLIST 3: NHẬN DIỆN CẢM XÚC BỐI RỐI / NẢN CHÍ KHÔNG XÂM LẤN (AFFECT)
    # ==========================================================================
    def test_12_non_intrusive_affect_detection_confusion_and_frustration(self):
        print("\n--- [TEST 12] Kiểm thử Nhận diện Cảm xúc Không Xâm lấn (Affect Detection) ---")
        
        # 1. Trạng thái bình thường / Tập trung (ENGAGED_FLOW)
        flow_res = AIDependencyDetector.detect_affective_state(
            debug_duration_sec=40.0,
            idle_hesitation_sec=10.0,
            consecutive_errors=0
        )
        self.assertEqual(flow_res["affective_state"], "ENGAGED_FLOW")
        self.assertFalse(flow_res["should_intervene"])
        print(f"  ✓ Dưới 60s, không lỗi: Trạng thái = {flow_res['affective_state']}.")

        # 2. Trạng thái Bối rối (CONFUSED_STRUGGLING) khi ngập ngừng > 45s hoặc 2 lỗi liên tiếp
        confused_res = AIDependencyDetector.detect_affective_state(
            debug_duration_sec=80.0,
            idle_hesitation_sec=50.0,  # Ngập ngừng > 45s
            consecutive_errors=2
        )
        self.assertEqual(confused_res["affective_state"], "CONFUSED_STRUGGLING")
        self.assertTrue(confused_res["should_intervene"])
        self.assertEqual(confused_res["intervention_tier"], "SCAFFOLDING_TIER_1_CONCEPTUAL")
        print(f"  ✓ Ngập ngừng 50s + 2 lỗi: Nhận diện = {confused_res['affective_state']} (Tier 1 Conceptual).")

        # 3. Trạng thái Nản chí / Bế tắc (FRUSTRATED_STUCK) khi debug > 150s (affect_slow)
        frustrated_res = AIDependencyDetector.detect_affective_state(
            debug_duration_sec=165.0,  # > 150s
            idle_hesitation_sec=20.0,
            consecutive_errors=3
        )
        self.assertEqual(frustrated_res["affective_state"], "FRUSTRATED_STUCK")
        self.assertTrue(frustrated_res["affect_slow_triggered"])
        self.assertTrue(frustrated_res["should_intervene"])
        self.assertEqual(frustrated_res["intervention_tier"], "SCAFFOLDING_TIER_2_ALGORITHMIC")
        self.assertIn("kéo dài", frustrated_res["pedagogical_empathy_scaffold"])
        print(f"  ✓ Debug 165s (> 150s): Nhận diện = {frustrated_res['affective_state']} (Thấu cảm sư phạm Tier 2).")

        # 4. Kiểm tra nộp bài tích hợp trạng thái cảm xúc vào CSDL
        sub_affect = self.client.post("/api/sandbox/submit", json={
            "student_id": "SPTH_SV_2026_03",
            "student_name": "Phạm Quốc Tuấn",
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "code_snippet": "def search(nums, target): return -1",
            "custom_edge_tests": [],
            "debug_duration_sec": 160.0,
            "affective_state": "FRUSTRATED_STUCK"
        })
        self.assertEqual(sub_affect.status_code, 200)
        self.assertEqual(sub_affect.json()["affective_state"], "FRUSTRATED_STUCK")
        print(f"  ✓ Đã lưu vết trạng thái cảm xúc FRUSTRATED_STUCK và thời gian debug 160.0s vào CSDL.")

    # ==========================================================================
    # KIỂM THỬ TỔNG HỢP CỔNG GIẢNG VIÊN VÀ BỘ DỮ LIỆU SPSS MASTER
    # ==========================================================================
    def test_13_teacher_dashboard_and_spss_telemetry_fields(self):
        print("\n--- [TEST 13] Kiểm thử Thống kê Giảng viên & Xuất Dữ liệu SPSS Telemetry ---")
        
        res_summary = self.client.get("/api/teacher/summary")
        self.assertEqual(res_summary.status_code, 200)
        summary = res_summary.json()
        self.assertIn("ai_dependency_alerts_count", summary)
        self.assertIn("code_tracing_passed_count", summary)
        self.assertIn("average_ai_similarity_percent", summary)
        self.assertIn("average_self_edit_percent", summary)
        print(f"  ✓ Thống kê Giảng viên bao gồm Telemetry AI: Cảnh báo AI = {summary['ai_dependency_alerts_count']}, Tracing Đạt = {summary['code_tracing_passed_count']}.")

        res_spss = self.client.get("/api/teacher/export-spss")
        self.assertEqual(res_spss.status_code, 200)
        header_line = res_spss.text.splitlines()[0]
        self.assertIn("AI_Similarity", header_line)
        self.assertIn("Self_Edit_Ratio", header_line)
        self.assertIn("Code_Tracing_Passed", header_line)
        self.assertIn("Affective_State", header_line)
        self.assertIn("Debug_Duration_Sec", header_line)
        print(f"  ✓ Header SPSS đầy đủ các biến nghiên cứu: {header_line}")


if __name__ == "__main__":
    unittest.main()
