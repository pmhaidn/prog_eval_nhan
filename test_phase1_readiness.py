# -*- coding: utf-8 -*-
"""Phase 1 production-readiness tests (auth, groups, consent, hidden tests, assistant, telemetry,
code tracing, HITL review + kappa, export, PDF). Runs on a temp DB via _prog_eval_test_env."""

import _prog_eval_test_env as env  # must be first

import csv
import hashlib
import io
import json
import os
import unittest
from unittest import mock

from packages.common import security
from packages.common.research_export import pseudonymize
from packages.eval_engine import database as dbm
from packages.eval_engine.agreement import quadratic_weighted_kappa, percent_agreement
from packages.eval_engine.ai_assistant import make_no_code_output_filter, template_reply
from packages.eval_engine.code_sandbox import ProgrammingCodeSandbox
from packages.eval_engine.code_tracing_engine import normalize_answer
from packages.eval_engine.edge_case_analyzer import EdgeCaseAnalyzer
from packages.eval_engine.pedagogical_guard import HINT_1, HINT_2, HINT_3, PedagogicalRuleGuard

TASK1 = "TASK_ALGO_BINARY_SEARCH_ROTATED"
TASK2 = "TASK_ARRAY_TWO_SUM"
GOOD_SEARCH = "def search(nums, target):\n    for i, n in enumerate(nums):\n        if n == target:\n            return i\n    return -1\n"
BAD_SEARCH = "def search(nums, target):\n    return 0\n"
GOOD_TWO_SUM = ("def two_sum(nums, target):\n    seen = {}\n    for i, n in enumerate(nums):\n"
                "        if target - n in seen:\n            return [seen[target - n], i]\n        seen[n] = i\n    return []\n")
EDGES = [{"input_args": {"nums": [], "target": 5}, "expected_output": -1, "edge_description": "rỗng"},
         {"input_args": {"nums": [5], "target": 5}, "expected_output": 0, "edge_description": "1 phần tử"}]


def _db():
    return dbm.SessionLocal()


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()
        cls.staff = env.headers("gv_phase1", "instructor")
        cls.staff2 = env.headers("gv_phase1_b", "instructor")

    def submit(self, h, code=GOOD_SEARCH, edges=EDGES, task=TASK1, **extra):
        r = self.c.post("/api/sandbox/submit", headers=h, json={"task_id": task, "code_snippet": code,
                                                               "custom_edge_tests": edges, **extra})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def enroll(self, user_id, group, rnd=1, course_code="PHASE1-C"):
        r = self.c.get("/api/study/courses", headers=self.staff).json()
        course = next((x for x in r if x["code"] == course_code), None)
        if not course:
            cid = self.c.post("/api/study/courses", headers=self.staff,
                              json={"code": course_code, "name": "Lập trình Python"}).json()["id"]
        else:
            cid = course["id"]
        env.ensure_user(user_id)
        r = self.c.post("/api/study/enrollments", headers=self.staff,
                        json={"course_id": cid, "user_id": user_id, "study_group": group, "experiment_round": rnd})
        self.assertEqual(r.status_code, 200, r.text)
        return cid


class AuthTests(_Base):
    def test_login_logout_me_and_401_403(self):
        c = self.c
        self.assertEqual(c.get("/api/tasks").status_code, 401)
        r = c.get("/", follow_redirects=False)
        self.assertEqual(r.status_code, 303)
        self.assertTrue(r.headers["location"].startswith("/login"))
        self.assertEqual(c.get("/login").status_code, 200)
        self.assertEqual(c.post("/api/auth/login", json={"username": "admin_test", "password": "wrong"}).status_code, 401)
        r = c.post("/api/auth/login", json={"username": "admin_test", "password": "Admin-Test-Pass-2026"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["home"], "/teacher")
        self.assertIn("access_token", r.cookies)
        me = c.get("/api/auth/me").json()  # cookie session
        self.assertEqual(me["role"], "admin")
        c.post("/api/auth/logout")
        c.cookies.clear()
        self.assertEqual(c.get("/api/auth/me").status_code, 401)
        student = env.headers("auth_student")
        self.assertEqual(c.get("/api/teacher/summary", headers=student).status_code, 403)
        self.assertEqual(c.get("/api/teacher/export-spss", headers=student).status_code, 403)
        self.assertEqual(c.get("/api/teacher/export-pdf/latest", headers=student).status_code, 403)
        r = c.get("/teacher", headers=student, follow_redirects=False)
        self.assertEqual(r.status_code, 303)

    def test_legacy_hash_rehashed_and_rate_limit(self):
        db = _db()
        db.add(dbm.User(id="legacy_u", username="legacy_u", full_name="Legacy", role="student",
                        password_hash=hashlib.sha256(b"Legacy-Pass-1").hexdigest()))
        db.commit()
        db.close()
        r = self.c.post("/api/auth/login", json={"username": "legacy_u", "password": "Legacy-Pass-1"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["home"], "/")
        db = _db()
        self.assertTrue(db.query(dbm.User).filter(dbm.User.id == "legacy_u").first().password_hash.startswith("scrypt$"))
        db.close()
        self.c.cookies.clear()
        codes = [self.c.post("/api/auth/login", json={"username": "ratelimit_u", "password": "x"}).status_code
                 for _ in range(10)]
        self.assertIn(429, codes)

    def test_staff_creates_students_and_change_password(self):
        r = self.c.post("/api/admin/students", headers=self.staff, json={"username": "new_sv_01", "full_name": "SV Mới"})
        self.assertEqual(r.status_code, 200, r.text)
        temp = r.json()["temp_password"]
        self.assertTrue(temp)
        r = self.c.post("/api/admin/students/import", headers=self.staff,
                        json={"csv_text": "username,full_name\nnew_sv_02,Nguyễn Văn B\nnew_sv_01,Dup\nbad user,X\n"})
        d = r.json()
        self.assertEqual(d["created"], 1)
        self.assertEqual(len(d["errors"]), 1)
        self.assertEqual(self.c.post("/api/admin/students", headers=env.headers("plain_sv"),
                                     json={"username": "x_1", "full_name": "x"}).status_code, 403)
        tok = self.c.post("/api/auth/login", json={"username": "new_sv_01", "password": temp}).json()["token"]
        h = {"Authorization": "Bearer " + tok}
        self.assertEqual(self.c.post("/api/auth/change-password", headers=h,
                                     json={"current_password": temp, "new_password": "short"}).status_code, 422)
        self.assertEqual(self.c.post("/api/auth/change-password", headers=h,
                                     json={"current_password": temp, "new_password": "A-much-better-pass-9"}).status_code, 200)
        self.c.cookies.clear()

    def test_student_cannot_read_other_student_data(self):
        a, b = env.headers("own_a"), env.headers("own_b")
        self.submit(a)
        self.assertEqual(self.c.get("/api/submissions/own_a", headers=a).status_code, 200)
        self.assertEqual(self.c.get("/api/submissions/own_a", headers=b).status_code, 403)
        self.assertEqual(self.c.get("/api/submissions/own_a", headers=self.staff).status_code, 200)

    def test_cors_not_wildcard(self):
        r = self.c.options("/api/tasks", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
        self.assertNotEqual(r.headers.get("access-control-allow-origin"), "*")


class HiddenTestsTests(_Base):
    def test_task_detail_has_only_public_tests(self):
        h = env.headers("hidden_u")
        r = self.c.get(f"/api/tasks/{TASK1}", headers=h)
        d = r.json()
        self.assertTrue(all("hidden" not in t for t in d["standard_tests"]))
        self.assertEqual(len(d["standard_tests"]), d["public_tests_count"])
        self.assertGreater(d["hidden_tests_count"], 0)
        self.assertNotIn("reference_solution", r.text)
        self.assertNotIn("[6, 7, 1, 2, 3, 4, 5]", r.text.replace(",", ", ").replace(",  ", ", "))
        self.assertNotIn("6,7,1,2,3,4,5", r.text.replace(" ", ""))
        lst = self.c.get("/api/tasks", headers=h).text
        self.assertNotIn("6,7,1,2,3,4,5", lst.replace(" ", ""))
        self.assertNotIn("reference_solution", lst)
        run = self.c.post("/api/sandbox/run-tests", headers=h, json={"task_id": TASK1, "code_snippet": GOOD_SEARCH}).json()
        hidden = [x for x in run["standard_results"] if x["hidden"]]
        self.assertTrue(hidden)
        self.assertTrue(all(x["input_args"] is None and x["expected_output"] is None and x["actual_output"] is None
                            for x in hidden))
        self.assertNotIn("6,7,1,2,3,4,5", json.dumps(run).replace(" ", ""))


class AssistantTests(_Base):
    def test_filter_blocks_code_and_allows_prose(self):
        f = make_no_code_output_filter("search")
        self.assertIsNotNone(f("Đây:\n```python\nprint(1)\n```"))
        self.assertIsNotNone(f("def search(nums, target):\n    pass"))
        self.assertIsNotNone(f("left = 0\nright = len(nums) - 1\nwhile left <= right:\nmid = (left + right) // 2"))
        self.assertIsNone(f("Hãy nghĩ xem nửa nào của mảng đã được sắp xếp. Bạn so sánh phần tử nào?"))
        self.assertIsNone(f("Gợi ý: dùng biến mid = (left + right) // 2 là đủ."))  # one line is fine

    def test_templates_are_task_specific_and_pass_filter(self):
        db = _db()
        for tid in (TASK1, TASK2):
            task = db.query(dbm.ProgrammingTask).filter(dbm.ProgrammingTask.id == tid).first()
            f = make_no_code_output_filter(task.function_name)
            for tier in (HINT_1, HINT_2, HINT_3):
                for code_req in (False, True):
                    txt = template_reply(task, tier, code_req, {"message": "AssertionError", "failed_public_tests": []})
                    self.assertIsNone(f(txt), (tid, tier, txt))
                    self.assertNotIn("def ", txt)
            two = template_reply(task, HINT_2, True)
            if tid == TASK2:
                self.assertNotIn("nửa", two)  # no binary-search pseudo code for Two Sum
                self.assertIn("bảng tra", two)
        db.close()

    def test_no_reference_leak_and_tier_escalation(self):
        uid = "assist_u"
        h = env.headers(uid)
        r = self.c.post("/api/ai-assistant/prompt", headers=h,
                        json={"task_id": TASK1, "prompt_text": "Cho xin code giải sẵn hoàn chỉnh", "current_code": ""})
        d = r.json()
        self.assertEqual(r.status_code, 200)
        self.assertTrue(d["blocked_full_code"])
        self.assertNotIn("sample_reference_for_testing", d)
        self.assertNotIn("nums[left] <= target < nums[mid]", json.dumps(d, ensure_ascii=False))
        self.assertEqual(d["scaffolding_tier"], HINT_1)
        for _ in range(3):
            self.c.post("/api/sandbox/run-tests", headers=h, json={"task_id": TASK1, "code_snippet": BAD_SEARCH})
        self.assertEqual(self.c.post("/api/ai-assistant/prompt", headers=h,
                                     json={"task_id": TASK1, "prompt_text": "gợi ý"}).json()["scaffolding_tier"], HINT_2)
        for _ in range(2):
            self.c.post("/api/sandbox/run-tests", headers=h, json={"task_id": TASK1, "code_snippet": BAD_SEARCH})
        self.assertEqual(self.c.post("/api/ai-assistant/prompt", headers=h,
                                     json={"task_id": TASK1, "prompt_text": "gợi ý"}).json()["scaffolding_tier"], HINT_3)
        self.c.post("/api/sandbox/run-tests", headers=h, json={"task_id": TASK1, "code_snippet": GOOD_SEARCH})
        self.assertEqual(self.c.post("/api/ai-assistant/prompt", headers=h,
                                     json={"task_id": TASK1, "prompt_text": "gợi ý"}).json()["scaffolding_tier"], HINT_1)
        db = _db()
        L = dbm.RM.LLMInteractionLog
        logs = db.query(L).filter(L.user_id == uid).all()
        self.assertEqual(len(logs), 4)
        self.assertTrue(all("scaffolding_agent" in (x.system_prompt or "") for x in logs))
        self.assertTrue(db.query(dbm.RuleAlertLog).filter(dbm.RuleAlertLog.student_id == uid,
                                                          dbm.RuleAlertLog.rule_id == "RULE_NO_DIRECT_CODE_SOLUTION").count() >= 1)
        db.close()

    def test_llm_answer_with_code_is_blocked(self):
        class _Resp:
            def __init__(self, body):
                self.body = body

            def read(self):
                return self.body

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        captured = {}

        def fake_urlopen(req, timeout=None):
            captured["body"] = json.loads(req.data.decode("utf-8"))
            text = "Đây là lời giải:\n```python\ndef search(nums, target):\n    return nums.index(target)\n```"
            return _Resp(json.dumps({"model": "fake", "choices": [{"message": {"content": text}}]}).encode())

        uid = "assist_llm_u"
        h = env.headers(uid)
        with mock.patch.dict(os.environ, {"LLM_API_KEY": "fake-key"}), \
                mock.patch("packages.common.llm_gateway.urllib.request.urlopen", side_effect=fake_urlopen):
            d = self.c.post("/api/ai-assistant/prompt", headers=h,
                            json={"task_id": TASK1, "prompt_text": "giúp mình với", "current_code": "def search(nums, target):\n    pass"}).json()
        self.assertTrue(d["blocked_full_code"])
        self.assertNotIn("```", d["message"])
        self.assertEqual(d["source"], "template")
        sysmsg = captured["body"]["messages"][0]["content"]
        self.assertIn("pedagogical_guard", sysmsg)
        self.assertIn("Tuyệt đối không viết code hoàn chỉnh", sysmsg)
        usermsg = captured["body"]["messages"][1]["content"]
        self.assertIn("def search(nums, target):", usermsg)  # student's current code is in context
        self.assertNotIn("nums[left] <= target < nums[mid]", usermsg)  # never the reference solution
        db = _db()
        L = dbm.RM.LLMInteractionLog
        rec = db.query(L).filter(L.user_id == uid).one()
        self.assertTrue(rec.blocked)
        db.close()


class ControlGroupTests(_Base):
    def test_control_gets_no_intervention_but_is_logged(self):
        uid = "control_u"
        self.enroll(uid, "CONTROL")
        h = env.headers(uid)
        d = self.c.post("/api/ai-assistant/prompt", headers=h, json={"task_id": TASK1, "prompt_text": "gợi ý"}).json()
        self.assertFalse(d["enabled"])
        sub = self.submit(h, edges=[])
        self.assertEqual(sub["status"], "passed")
        self.assertEqual(sub["pedagogical_rule_alerts"], [])
        self.assertFalse(sub["is_edge_rule_triggered"])
        tel = self.c.post("/api/telemetry/analyze", headers=h, json={"task_id": TASK1}).json()
        self.assertFalse(tel["adaptation_enabled"])
        self.assertFalse(tel["affect_details"]["should_intervene"])
        db = _db()
        E = dbm.RM.EventLog
        self.assertEqual(db.query(E).filter(E.user_id == uid, E.event_type == "hint_request").count(), 1)
        s = db.query(dbm.Submission).filter(dbm.Submission.id == sub["submission_id"]).one()
        self.assertTrue(s.is_edge_rule_triggered)  # recorded for research
        self.assertEqual(s.study_group, "CONTROL")
        self.assertEqual(db.query(dbm.RM.LLMInteractionLog).filter(dbm.RM.LLMInteractionLog.user_id == uid).count(), 0)
        db.close()


class TelemetryTests(_Base):
    def test_server_side_ratio_from_events(self):
        uid = "tele_u"
        h = env.headers(uid)
        env.post_events(uid, [
            {"event_type": "task_open", "object_id": TASK1},
            {"event_type": "edit", "object_id": TASK1, "payload": {"origin": "setValue", "inserted_chars": 500}},
            {"event_type": "edit", "object_id": TASK1, "payload": {"origin": "+input", "inserted_chars": 100}},
            {"event_type": "edit", "object_id": TASK1, "payload": {"origin": "paste", "inserted_chars": 300}},
            {"event_type": "paste", "object_id": TASK1, "payload": {"chars": 300}},
            {"event_type": "edit", "object_id": TASK1, "payload": {"origin": "undo", "inserted_chars": 50}},
            {"event_type": "edit", "object_id": TASK2, "payload": {"origin": "+input", "inserted_chars": 999}},
            {"event_type": "run_tests", "object_id": TASK1, "payload": {"pass_ratio": 1.0}},  # server-owned: rejected
        ])
        sub = self.submit(h, student_self_edit_ratio=1.0, ai_similarity=0.0, keystrokes=99999, pasted_chars=0)
        t = sub["telemetry"]
        self.assertEqual(t["typed_chars"], 100)
        self.assertEqual(t["pasted_chars"], 300)
        self.assertEqual(t["paste_events"], 1)
        self.assertEqual(t["setvalue_chars_ignored"], 500)
        self.assertAlmostEqual(sub["student_self_edit_ratio"], 0.25)
        db = _db()
        s = db.query(dbm.Submission).filter(dbm.Submission.id == sub["submission_id"]).one()
        self.assertAlmostEqual(s.student_self_edit_ratio, 0.25)
        self.assertEqual(s.typed_chars, 100)
        E = dbm.RM.EventLog
        self.assertEqual(db.query(E).filter(E.user_id == uid, E.event_type == "run_tests").count(), 0)
        self.assertEqual(db.query(E).filter(E.user_id == uid, E.event_type == "submit").count(), 1)
        db.close()

    def test_similarity_uses_llm_responses_not_reference(self):
        uid = "tele_sim_u"
        h = env.headers(uid)
        db = _db()
        ref = db.query(dbm.ProgrammingTask).filter(dbm.ProgrammingTask.id == TASK1).one().reference_solution
        db.close()
        sub = self.submit(h, code=ref)  # identical to the reference, but this student never got it from the LLM
        self.assertLess(sub["ai_prompt_copy_paste_similarity"], 0.5)
        self.assertNotEqual(sub["status"], "code_tracing_required")

    def test_attempt_number_and_run_log(self):
        uid = "attempt_u"
        h = env.headers(uid)
        self.c.post("/api/sandbox/run-tests", headers=h, json={"task_id": TASK2, "code_snippet": GOOD_TWO_SUM})
        self.assertEqual(self.submit(h, code=GOOD_TWO_SUM, edges=[], task=TASK2)["attempt_number"], 1)
        self.assertEqual(self.submit(h, code=GOOD_TWO_SUM, edges=[], task=TASK2)["attempt_number"], 2)
        db = _db()
        run = db.query(dbm.RunLog).filter(dbm.RunLog.student_id == uid).one()
        self.assertEqual(run.code_snapshot, GOOD_TWO_SUM)
        self.assertEqual(run.pass_ratio, 1.0)
        E = dbm.RM.EventLog
        ev = db.query(E).filter(E.user_id == uid, E.event_type == "run_tests").one()
        self.assertEqual(json.loads(ev.payload)["run_log_id"], run.id)
        db.close()


class TracingTests(_Base):
    def test_unknown_or_foreign_challenge_404(self):
        h = env.headers("trace_u")
        r = self.c.post("/api/code-tracing/verify", headers=h,
                        json={"task_id": TASK1, "challenge_id": "TRACE_ROTATED_BS_01", "answers": {"q1_mid": "3"}})
        self.assertEqual(r.status_code, 404)
        self.submit(h)
        ch = self.c.get("/api/code-tracing/challenge", params={"task_id": TASK1}, headers=h).json()
        other = env.headers("trace_other")
        r = self.c.post("/api/code-tracing/verify", headers=other,
                        json={"task_id": TASK1, "challenge_id": ch["challenge_id"], "answers": {}})
        self.assertEqual(r.status_code, 404)
        self.assertNotIn("accepted", json.dumps(ch))
        self.assertNotIn("explanation", json.dumps(ch))

    def test_two_sum_has_predefined_challenge_and_predict_question(self):
        h = env.headers("trace_ts")
        self.submit(h, code=GOOD_TWO_SUM, edges=[], task=TASK2)
        ch = self.c.get("/api/code-tracing/challenge", params={"task_id": TASK2}, headers=h).json()
        ids = [q["id"] for q in ch["questions"]]
        self.assertIn("q1_diff0", ids)
        self.assertIn("q_predict_output", ids)

    def test_exact_answer_comparison(self):
        self.assertEqual(normalize_answer(" [0, 1] "), normalize_answer("[0,1]"))
        self.assertEqual(normalize_answer("Đúng"), "true")
        self.assertNotEqual(normalize_answer("33"), normalize_answer("3"))
        h = env.headers("trace_exact")
        self.submit(h)
        ch = self.c.get("/api/code-tracing/challenge", params={"task_id": TASK1}, headers=h).json()
        answers = {k: f"{v} hoặc 99" for k, v in env.challenge_answers(ch["challenge_id"]).items()}
        r = self.c.post("/api/code-tracing/verify", headers=h,
                        json={"task_id": TASK1, "challenge_id": ch["challenge_id"], "answers": answers}).json()
        self.assertEqual(r["correct_count"], 0)

    def test_tracing_required_and_only_counts_after_warning(self):
        uid = "trace_dep"
        h = env.headers(uid)
        db = _db()
        ref = db.query(dbm.ProgrammingTask).filter(dbm.ProgrammingTask.id == TASK1).one().reference_solution
        db.close()
        # voluntary tracing practice BEFORE any warning must not pre-clear the warning
        self.submit(h, code=GOOD_SEARCH)
        pre = self.c.get("/api/code-tracing/challenge", params={"task_id": TASK1}, headers=h).json()
        ok = self.c.post("/api/code-tracing/verify", headers=h, json={"task_id": TASK1, "challenge_id": pre["challenge_id"],
                                                                      "answers": env.challenge_answers(pre["challenge_id"])}).json()
        self.assertTrue(ok["passed"])
        env.add_llm_response(uid, TASK1, ref)
        sub = self.submit(h, code=ref, code_tracing_passed=True)
        self.assertEqual(sub["status"], "code_tracing_required")
        self.assertFalse(sub["code_tracing_passed"])
        # passing a tracing challenge for ANOTHER task does not count
        self.submit(h, code=GOOD_TWO_SUM, edges=[], task=TASK2)
        other = self.c.get("/api/code-tracing/challenge", params={"task_id": TASK2}, headers=h).json()
        self.c.post("/api/code-tracing/verify", headers=h, json={"task_id": TASK2, "challenge_id": other["challenge_id"],
                                                                 "answers": env.challenge_answers(other["challenge_id"])})
        self.assertEqual(self.submit(h, code=ref)["status"], "code_tracing_required")


class ReviewTests(_Base):
    def test_review_flow_and_kappa(self):
        subs = []
        for i in range(4):
            h = env.headers(f"rev_u{i}")
            subs.append(self.submit(h, edges=EDGES if i % 2 else [])["submission_id"])
        student = env.headers("rev_u0")
        self.assertEqual(self.c.post(f"/api/teacher/submissions/{subs[0]}/reviews", headers=student,
                                     json={"decision": "accept"}).status_code, 403)
        pending = self.c.get("/api/teacher/reviews/pending", headers=self.staff).json()
        self.assertTrue(set(subs) <= {p["id"] for p in pending})
        det = self.c.get(f"/api/teacher/submissions/{subs[0]}", headers=self.staff).json()
        for k in ("code_snippet", "execution", "telemetry", "rule_alerts", "tracing_logs", "llm_log", "ai_rubric"):
            self.assertIn(k, det)
        self.assertIn("evidence", det["ai_rubric"])
        ai_before = det["ai_rubric"]["scores"]

        self.assertEqual(self.c.post(f"/api/teacher/submissions/{subs[0]}/reviews", headers=self.staff,
                                     json={"decision": "adjust", "scores": {"D1": 2}}).status_code, 422)
        self.assertEqual(self.c.post(f"/api/teacher/submissions/{subs[0]}/reviews", headers=self.staff,
                                     json={"decision": "adjust", "reason": "x",
                                           "scores": {d: 5 for d in ai_before}}).status_code, 422)
        primary = [[1, 2, 3, 4, 2, 3], [2, 2, 2, 2, 2, 2], [3, 3, 3, 3, 3, 3], [4, 4, 4, 4, 4, 4]]
        secondary = [[2, 2, 3, 4, 1, 4], [2, 2, 2, 2, 2, 2], [3, 3, 3, 3, 3, 3], [4, 4, 4, 4, 4, 4]]
        for sid, p, s in zip(subs, primary, secondary):
            r = self.c.post(f"/api/teacher/submissions/{sid}/reviews", headers=self.staff,
                            json={"rater_role": "primary", "decision": "adjust", "reason": "Chấm lại <b>xss</b>",
                                  "scores": dict(zip(["D1", "D2", "D3", "D4", "D5", "D6"], p))})
            self.assertEqual(r.status_code, 200, r.text)
            r = self.c.post(f"/api/teacher/submissions/{sid}/reviews", headers=self.staff2,
                            json={"rater_role": "secondary", "decision": "adjust", "reason": "Độc lập",
                                  "scores": dict(zip(["D1", "D2", "D3", "D4", "D5", "D6"], s))})
            self.assertEqual(r.status_code, 200, r.text)
        # same rater cannot be both primary and secondary
        self.assertEqual(self.c.post(f"/api/teacher/submissions/{subs[0]}/reviews", headers=self.staff,
                                     json={"rater_role": "secondary", "decision": "accept"}).status_code, 409)
        det2 = self.c.get(f"/api/teacher/submissions/{subs[0]}", headers=self.staff).json()
        self.assertEqual(det2["ai_rubric"]["scores"], ai_before)  # AI scores untouched
        db = _db()
        self.assertGreaterEqual(db.query(dbm.RM.AuditLog).filter(dbm.RM.AuditLog.action == "RUBRIC_REVIEW").count(), 8)
        db.close()
        ag = self.c.get("/api/teacher/reviews/agreement", headers=self.staff).json()
        self.assertGreaterEqual(ag["submissions_with_both_reviews"], 4)
        self.assertIn("quadratic_weighted_kappa", ag["domains"]["D1"])
        pending_after = {p["id"] for p in self.c.get("/api/teacher/reviews/pending", headers=self.staff).json()}
        self.assertFalse(set(subs) & pending_after)

    def test_kappa_math(self):
        a, b = [1, 2, 3, 4, 2, 3], [2, 2, 3, 4, 1, 4]
        self.assertAlmostEqual(quadratic_weighted_kappa(a, b), 0.7692, places=4)  # = sklearn cohen_kappa_score(quadratic)
        self.assertEqual(quadratic_weighted_kappa([1, 2, 3], [1, 2, 3]), 1.0)
        self.assertIsNone(quadratic_weighted_kappa([2, 2], [2, 2]))
        self.assertEqual(percent_agreement(a, b), 50.0)


class ExportTests(_Base):
    def test_export_pseudonymised_consenting_only_with_codebook(self):
        yes, no = "exp_yes", "exp_no"
        self.enroll(yes, "EXPERIMENTAL", rnd=2, course_code="EXP-C")
        for u, g in ((yes, True), (no, False)):
            env.consent(u, g)
            self.submit(env.headers(u))
        text = self.c.get("/api/teacher/export-spss", headers=self.staff).text
        rows = list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))
        self.assertNotIn(yes, text)
        self.assertNotIn(no, text)
        self.assertNotIn("Người dùng exp_yes", text)
        mine = [r for r in rows if r["participant_id"] == pseudonymize(yes)]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["study_group"], "EXPERIMENTAL")
        self.assertEqual(mine[0]["experiment_round"], "2")
        self.assertEqual(mine[0]["course_code"], "EXP-C")
        self.assertEqual(mine[0]["attempt_number"], "1")
        self.assertFalse([r for r in rows if r["participant_id"] == pseudonymize(no)])
        cb = self.c.get("/api/teacher/export-spss/codebook.csv", headers=self.staff)
        self.assertEqual(cb.status_code, 200)
        names = {r["name"] for r in csv.DictReader(io.StringIO(cb.text.lstrip("\ufeff")))}
        self.assertTrue(set(rows[0].keys()) <= names)
        self.assertEqual(self.c.get("/api/teacher/codebook.csv", headers=env.headers(yes)).status_code, 403)


class PdfTests(_Base):
    def test_pdf_real_submission_and_404(self):
        h = env.headers("pdf_u")
        sid = self.submit(h, edges=[])["submission_id"]
        r = self.c.get(f"/api/teacher/export-pdf/{sid}", headers=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.assertEqual(self.c.get("/api/teacher/export-pdf/does_not_exist", headers=self.staff).status_code, 404)
        self.c.post(f"/api/teacher/submissions/{sid}/reviews", headers=self.staff,
                    json={"rater_role": "primary", "decision": "reject", "reason": "Cần làm lại <script>"})
        r = self.c.get(f"/api/teacher/export-pdf/{sid}", headers=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_report_values_not_rescaled(self):
        from packages.eval_engine import report_generator as rg
        d = {"tests_passed_ratio": 0.0, "custom_edge_tests_created": 0, "self_edit_ratio": 0.0, "rubric_scores": {"D1": 1.0}}
        txt = rg.auto_comment(d)
        self.assertIn("0%", txt)
        self.assertEqual(rg._pct(0.0), "0.0%")
        self.assertEqual(rg._pct(0.42), "42.0%")
        pdf = rg.generate_student_competency_pdf({"student_id": "<x>", "student_name": "Nguyễn & <b>", "task_title": "T",
                                                  "submitted_at": dbm.utcnow(), "rubric_scores": {}, "overall_score": None})
        self.assertTrue(pdf.startswith(b"%PDF"))


class EngineTests(unittest.TestCase):
    def test_edge_analyzer_nested_unhashable(self):
        a = EdgeCaseAnalyzer.analyze_submission_edge_cases([{"input_args": {"grid": [[1, 2], [1, 2]]}, "expected_output": 0},
                                                            {"input_args": [[{"a": 1}, {"a": 1}]], "expected_output": 0}])
        self.assertIn("DUPLICATE_ELEMENTS", a["categories_covered"])

    def test_rules_loaded_from_tenant_config(self):
        r = PedagogicalRuleGuard.rule("RULE_MANDATORY_EDGE_CASE_TEST")
        self.assertIn("< 2", r["condition"])
        self.assertEqual(PedagogicalRuleGuard.min_edge_tests(), 2)
        self.assertEqual(PedagogicalRuleGuard.scaffolding_tier_for(3), HINT_2)
        self.assertEqual(PedagogicalRuleGuard.scaffolding_tier_for(5), HINT_3)

    def test_sandbox_reference_validation(self):
        sb = ProgrammingCodeSandbox()
        ref = "def f(x):\n    if x < 0:\n        raise ValueError('neg')\n    return x * 2\n"
        res = sb.execute_and_test("def f(x):\n    return x + x\n", [{"input_args": [1], "expected_output": 2}],
                                  [{"input_args": [3], "expected_output": 6}, {"input_args": [-1], "expected_output": -2},
                                   {"input_args": [3], "expected_output": 6}, {"input_args": [4], "expected_output": 9}],
                                  "f", reference_solution=ref)
        self.assertEqual(res["custom_edge_tests_created"], 1)
        self.assertEqual([e["counted"] for e in res["edge_results"]], [True, False, False, False])
        self.assertFalse(res["edge_results"][1]["input_valid"])
        self.assertFalse(res["edge_results"][3]["expected_verified"])


if __name__ == "__main__":
    unittest.main()
