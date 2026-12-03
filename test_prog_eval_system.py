# -*- coding: utf-8 -*-
"""
COMPREHENSIVE TEST SUITE FOR PROG EVAL AGENT
1. Web IDE nộp bài lập trình cho SV Sư phạm Tin học
2. Sandbox chạy tự động bộ test case chuẩn & đếm số custom_edge_tests_created (hợp lệ, phân biệt)
3. RULE_MANDATORY_EDGE_CASE_TEST khi chưa đủ test biên
Phase 1: chạy trên DB tạm (DATA_DIR tạm thời), có đăng nhập; telemetry/tracing tính ở máy chủ.
NCS Nguyễn Trọng Nhân
"""

import _prog_eval_test_env as env  # must be first: isolates DATA_DIR / DB

import unittest

from packages.eval_engine.code_sandbox import ProgrammingCodeSandbox
from packages.eval_engine.edge_case_analyzer import EdgeCaseAnalyzer
from packages.eval_engine.ai_dependency_detector import AIDependencyDetector

TASK1 = "TASK_ALGO_BINARY_SEARCH_ROTATED"

AI_CODE = """def search(nums, target):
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

LINEAR_CODE = """def search(nums, target):
    for i, num in enumerate(nums):
        if num == target:
            return i
    return -1
"""

TWO_EDGES = [
    {"input_args": {"nums": [], "target": 5}, "expected_output": -1, "edge_description": "Mảng rỗng"},
    {"input_args": {"nums": [5], "target": 5}, "expected_output": 0, "edge_description": "1 phần tử"},
]


class TestProgEvalSystem(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = env.client()
        cls.sandbox = ProgrammingCodeSandbox(timeout_seconds=3.0)
        cls.h1 = env.headers("SPTH_SV_2026_01")
        cls.h2 = env.headers("SPTH_SV_2026_02")
        cls.h3 = env.headers("SPTH_SV_2026_03")
        cls.hgv = env.headers("gv_test", "instructor")
        for u in ("SPTH_SV_2026_01", "SPTH_SV_2026_02", "SPTH_SV_2026_03"):
            env.consent(u, True)

    def test_01_web_ide_pages_and_tasks(self):
        res_ide = self.client.get("/", headers=self.h1)
        self.assertEqual(res_ide.status_code, 200)
        for text in ("Web IDE Đa Ngôn Ngữ", "prog_eval_agent", "PROG-COMP-AI-SPTH-2026", "Bộ Test Biên Tự Tạo"):
            self.assertIn(text, res_ide.text)
        self.assertNotIn("SPTH_SV_2026_01", res_ide.text)  # no hard-coded student id
        self.assertIn("function esc(", res_ide.text)

        res_teacher = self.client.get("/teacher", headers=self.hgv)
        self.assertEqual(res_teacher.status_code, 200)
        self.assertIn("Cổng Giảng viên Sư phạm", res_teacher.text)

        res_tasks = self.client.get("/api/tasks", headers=self.h1)
        self.assertEqual(res_tasks.status_code, 200)
        tasks = res_tasks.json()
        self.assertGreaterEqual(len(tasks), 2)
        task1 = next(t for t in tasks if t["id"] == TASK1)
        self.assertIn("search", task1["function_name"])
        self.assertGreaterEqual(task1["standard_tests_count"], 4)
        self.assertGreaterEqual(task1["hidden_tests_count"], 1)

    def test_02_sandbox_standard_tests_execution(self):
        std_tests = [
            {"input_args": {"nums": [4, 5, 6, 7, 0, 1, 2], "target": 0}, "expected_output": 4},
            {"input_args": {"nums": [4, 5, 6, 7, 0, 1, 2], "target": 3}, "expected_output": -1},
            {"input_args": {"nums": [1], "target": 0}, "expected_output": -1},
            {"input_args": {"nums": [6, 7, 1, 2, 3, 4, 5], "target": 7}, "expected_output": 1},
        ]
        res = self.sandbox.execute_and_test(AI_CODE, std_tests, [], "search")
        self.assertTrue(res["success"])
        self.assertEqual(res["standard_tests_passed"], 4)
        self.assertEqual(res["test_cases_passed_ratio"], 1.0)
        self.assertGreater(res["execution_time_ms"], 0)

    def test_03_sandbox_security_and_timeout(self):
        res_sec = self.sandbox.execute_and_test("import os\ndef search(nums, target):\n    return 0", [], [], "search")
        self.assertFalse(res_sec["success"])
        self.assertIn("bảo mật", res_sec["message"])

        res_inp = self.sandbox.execute_and_test("def search(nums, target):\n    x = input()\n    return 0", [], [], "search")
        self.assertFalse(res_inp["success"])
        self.assertIn("input()", res_inp["message"])

        infinite_loop = "def search(nums, target):\n    while True:\n        pass\n    return -1"
        res_timeout = self.sandbox.execute_and_test(
            infinite_loop, [{"input_args": {"nums": [1], "target": 1}, "expected_output": 0}], [], "search")
        self.assertFalse(res_timeout["success"])
        self.assertEqual(res_timeout["error_type"], "TimeoutExpired")

    def test_04_custom_edge_tests_counting_and_analysis(self):
        custom_edges = [
            {"input_args": {"nums": [], "target": 5}, "expected_output": -1, "edge_description": "Mảng rỗng"},
            {"input_args": {"nums": [5], "target": 5}, "expected_output": 0, "edge_description": "Mảng 1 phần tử trùng target"},
            {"input_args": {"nums": [-5, -2, -1, -9], "target": -2}, "expected_output": 1, "edge_description": "Tập giá trị số âm"},
        ]
        analysis = EdgeCaseAnalyzer.analyze_submission_edge_cases(custom_edges)
        self.assertEqual(analysis["custom_edge_tests_created"], 3)
        self.assertTrue(analysis["has_sufficient_edges"])
        for cat in ("EMPTY_CONTAINER", "SINGLE_ELEMENT", "NEGATIVE_VALUES"):
            self.assertIn(cat, analysis["categories_covered"])

    def _submit(self, headers, code, edges, **extra):
        payload = {"task_id": TASK1, "code_snippet": code, "custom_edge_tests": edges}
        payload.update(extra)
        res = self.client.post("/api/sandbox/submit", json=payload, headers=headers)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def test_05_rule_mandatory_edge_case_triggered_when_zero_edges(self):
        data = self._submit(self.h1, LINEAR_CODE, [], student_self_edit_ratio=0.95, ai_similarity=0.1)
        self.assertEqual(data["status"], "edge_case_required")
        self.assertTrue(data["is_edge_rule_triggered"])
        self.assertEqual(data["execution"]["test_cases_passed_ratio"], 1.0)
        self.assertEqual(data["edge_analysis"]["custom_edge_tests_created"], 0)
        edge_alert = next(a for a in data["pedagogical_rule_alerts"] if a["rule_id"] == "RULE_MANDATORY_EDGE_CASE_TEST")
        self.assertEqual(edge_alert["severity"], "MEDIUM")
        self.assertEqual(edge_alert["intervention"], "PROMPT_EDGE_CASE_CREATION")
        self.assertIn("tối thiểu 2 test biên", edge_alert["message"])
        self.assertEqual(edge_alert["missing_count"], 2)

    def test_06_rule_mandatory_edge_case_triggered_when_one_edge(self):
        data = self._submit(self.h1, LINEAR_CODE, TWO_EDGES[:1])
        self.assertTrue(data["is_edge_rule_triggered"])
        edge_alert = next(a for a in data["pedagogical_rule_alerts"] if a["rule_id"] == "RULE_MANDATORY_EDGE_CASE_TEST")
        self.assertEqual(edge_alert["missing_count"], 1)

    def test_06b_duplicate_or_wrong_edges_are_not_counted(self):
        edges = [TWO_EDGES[0], dict(TWO_EDGES[0]),  # duplicate
                 {"input_args": {"nums": [5], "target": 5}, "expected_output": 3},  # wrong declared expectation
                 {"input_args": {"nums": [4, 5, 6, 7, 0, 1, 2], "target": 0}, "expected_output": 4}]  # = public sample
        data = self._submit(self.h1, LINEAR_CODE, edges)
        self.assertEqual(data["edge_analysis"]["custom_edge_tests_created"], 1)
        self.assertEqual(data["edge_analysis"]["custom_edge_tests_submitted"], 4)
        self.assertTrue(data["is_edge_rule_triggered"])

    def test_07_rule_cleared_when_two_edges_provided(self):
        data = self._submit(self.h1, LINEAR_CODE, TWO_EDGES)
        self.assertFalse(data["is_edge_rule_triggered"])
        self.assertEqual(data["status"], "passed_mastery")
        self.assertGreaterEqual(data["edge_analysis"]["custom_edge_tests_created"], 2)
        rubric = data["rubric_assessment"]
        self.assertGreaterEqual(rubric["domain_scores"]["D4"], 3.0)
        self.assertEqual(rubric["scoring_method"], "heuristic_v1")
        self.assertIn("D4", rubric["evidence"])

    def test_08_teacher_summary_and_spss_export(self):
        self._submit(self.h1, LINEAR_CODE, [])
        summary = self.client.get("/api/teacher/summary", headers=self.hgv).json()
        self.assertGreater(summary["total_submissions"], 0)
        self.assertGreater(summary["edge_rule_triggers_count"], 0)
        res_spss = self.client.get("/api/teacher/export-spss", headers=self.hgv)
        self.assertEqual(res_spss.status_code, 200)
        header = res_spss.text.lstrip("\ufeff").splitlines()[0]
        self.assertIn("participant_id", header)
        self.assertIn("edge_tests_valid", header)
        self.assertNotIn("Student_Name", header)

    def test_09_telemetry_self_edit_and_ai_similarity(self):
        self.assertEqual(AIDependencyDetector.calculate_self_edit_ratio(180, 0, 150, typed_chars=150), 1.0)
        self.assertLess(AIDependencyDetector.calculate_self_edit_ratio(6, 320, 325, typed_chars=5), 0.15)
        self.assertGreater(AIDependencyDetector.calculate_ai_similarity(AI_CODE, reference_solutions=[AI_CODE]), 0.95)
        self.assertLess(AIDependencyDetector.calculate_ai_similarity(LINEAR_CODE, reference_solutions=[AI_CODE]), 0.65)
        self.assertGreater(AIDependencyDetector.max_similarity_to_responses(AI_CODE, ["```python\n" + AI_CODE + "```"]), 0.95)

        # server-side endpoint: paste-only telemetry + an LLM response identical to the code
        uid = "tele_api_user"
        h = env.headers(uid)
        env.post_events(uid, [{"event_type": "task_open", "object_id": TASK1},
                              {"event_type": "edit", "object_id": TASK1, "payload": {"origin": "paste", "inserted_chars": len(AI_CODE)}}])
        env.add_llm_response(uid, TASK1, AI_CODE)
        tel = self.client.post("/api/telemetry/analyze", headers=h,
                               json={"task_id": TASK1, "current_code": AI_CODE, "keystrokes": 9999, "typed_chars": 9999}).json()
        self.assertTrue(tel["is_ai_dependency_warning"])
        self.assertGreater(tel["ai_prompt_copy_paste_similarity"], 0.85)
        self.assertEqual(tel["student_self_edit_ratio"], 0.0)

    def test_10_rule_ai_dependency_triggers_code_tracing(self):
        env.add_llm_response("SPTH_SV_2026_02", TASK1, "```python\n" + AI_CODE + "```")
        data = self._submit(self.h2, AI_CODE, TWO_EDGES, student_self_edit_ratio=0.99, ai_similarity=0.0,
                            code_tracing_passed=True)  # client-sent values must be ignored
        self.assertEqual(data["status"], "code_tracing_required")
        self.assertTrue(data["is_ai_dependency_triggered"])
        self.assertFalse(data["code_tracing_passed"])
        challenge = data["code_tracing_challenge"]
        self.assertIsNotNone(challenge)
        self.assertTrue(challenge["challenge_id"].startswith("trc_"))
        self.assertGreaterEqual(challenge["total_questions"], 3)
        self.assertTrue(any(q["kind"] == "predict_output" for q in challenge["questions"]))
        ai_alert = next(a for a in data["pedagogical_rule_alerts"] if a["rule_id"] == "RULE_AI_DEPENDENCY_WARNING")
        self.assertEqual(ai_alert["severity"], "HIGH")
        self.assertEqual(ai_alert["intervention"], "TRIGGER_CODE_TRACING_CHALLENGE")
        self.assertEqual(ai_alert["status"], "ACTIVE_BLOCKING")
        self.assertIn("Cảnh báo phụ thuộc AI", ai_alert["message"])

    def test_11_code_tracing_verification_and_unlock(self):
        env.add_llm_response("SPTH_SV_2026_03", TASK1, AI_CODE)
        data = self._submit(self.h3, AI_CODE, TWO_EDGES)
        self.assertEqual(data["status"], "code_tracing_required")
        ch = data["code_tracing_challenge"]

        wrong = {q["id"]: "999" for q in ch["questions"]}
        r = self.client.post("/api/code-tracing/verify", headers=self.h3,
                             json={"task_id": TASK1, "challenge_id": ch["challenge_id"], "answers": wrong})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["passed"])
        self.assertEqual(r.json()["correct_count"], 0)
        # one attempt per challenge instance
        r = self.client.post("/api/code-tracing/verify", headers=self.h3,
                             json={"task_id": TASK1, "challenge_id": ch["challenge_id"], "answers": wrong})
        self.assertEqual(r.status_code, 409)
        # still blocked
        self.assertEqual(self._submit(self.h3, AI_CODE, TWO_EDGES)["status"], "code_tracing_required")

        ch2 = self.client.get("/api/code-tracing/challenge", params={"task_id": TASK1}, headers=self.h3).json()
        answers = env.challenge_answers(ch2["challenge_id"])
        r = self.client.post("/api/code-tracing/verify", headers=self.h3,
                             json={"task_id": TASK1, "challenge_id": ch2["challenge_id"], "answers": answers})
        self.assertTrue(r.json()["passed"], r.json())
        self.assertEqual(r.json()["score_percent"], 100.0)

        data_retry = self._submit(self.h3, AI_CODE, TWO_EDGES)
        self.assertEqual(data_retry["status"], "passed_mastery")
        self.assertFalse(data_retry["is_ai_dependency_triggered"])
        self.assertTrue(data_retry["code_tracing_passed"])
        self.assertGreaterEqual(data_retry["rubric_assessment"]["domain_scores"]["D6"], 3.0)

    def test_12_non_intrusive_affect_detection_confusion_and_frustration(self):
        flow = AIDependencyDetector.detect_affective_state(debug_duration_sec=40.0, idle_hesitation_sec=10.0, consecutive_errors=0)
        self.assertEqual(flow["affective_state"], "ENGAGED_FLOW")
        self.assertFalse(flow["should_intervene"])
        confused = AIDependencyDetector.detect_affective_state(debug_duration_sec=80.0, idle_hesitation_sec=50.0, consecutive_errors=2)
        self.assertEqual(confused["affective_state"], "CONFUSED_STRUGGLING")
        self.assertEqual(confused["intervention_tier"], "SCAFFOLDING_TIER_1_CONCEPTUAL")
        frustrated = AIDependencyDetector.detect_affective_state(debug_duration_sec=165.0, idle_hesitation_sec=20.0, consecutive_errors=3)
        self.assertEqual(frustrated["affective_state"], "FRUSTRATED_STUCK")
        self.assertTrue(frustrated["affect_slow_triggered"])
        self.assertIn("kéo dài", frustrated["pedagogical_empathy_scaffold"])

        # client-sent affect / debug duration are ignored; affect is computed server-side
        uid = "affect_user"
        h = env.headers(uid)
        sub = self.client.post("/api/sandbox/submit", headers=h, json={
            "task_id": TASK1, "code_snippet": "def search(nums, target): return -1", "custom_edge_tests": [],
            "debug_duration_sec": 160.0, "affective_state": "FRUSTRATED_STUCK"})
        self.assertEqual(sub.status_code, 200)
        self.assertEqual(sub.json()["affective_state"], "ENGAGED_FLOW")

    def test_13_teacher_dashboard_and_spss_telemetry_fields(self):
        summary = self.client.get("/api/teacher/summary", headers=self.hgv).json()
        for k in ("ai_dependency_alerts_count", "code_tracing_passed_count", "average_ai_similarity_percent",
                  "average_self_edit_percent"):
            self.assertIn(k, summary)
        header = self.client.get("/api/teacher/export-spss", headers=self.hgv).text.lstrip("\ufeff").splitlines()[0]
        for col in ("ai_similarity", "self_edit_ratio", "code_tracing_passed", "affective_state", "time_on_task_s",
                    "study_group", "experiment_round", "attempt_number", "AI_D1", "T1_D1", "T2_D6"):
            self.assertIn(col, header)


if __name__ == "__main__":
    unittest.main()
