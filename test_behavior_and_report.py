# -*- coding: utf-8 -*-
"""Tests for Task 1 (behavior_metrics.py) and Task 2 (report_generator.py AI+Rules narrative + cache)."""

import _prog_eval_test_env as env  # must be first

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from packages.common import llm_gateway
from packages.eval_engine import database as dbm
from packages.eval_engine.behavior_metrics import behavior_profile
from packages.eval_engine.report_generator import (
    build_student_brief,
    generate_pedagogical_narrative,
    generate_student_competency_pdf,
    rules_narrative,
)

TASK1 = "TASK_ALGO_BINARY_SEARCH_ROTATED"


class BehaviorAndReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()
        cls.staff = env.headers("gv_bh", "instructor")

    def test_behavior_profile_and_endpoints(self):
        s_hdr = env.headers("sv_bh1", "student")
        db = dbm.SessionLocal()
        try:
            u = db.query(dbm.User).filter(dbm.User.username == "sv_bh1").first()
            sub = dbm.Submission(
                student_id=u.id,
                student_name=u.full_name,
                task_id=TASK1,
                task_title="Binary Search",
                code_snippet="def search(nums, target): return -1",
                status="passed_mastery",
                test_cases_passed_ratio=1.0,
                custom_edge_tests_created=2,
                student_self_edit_ratio=0.80,
                ai_similarity=0.15,
                code_tracing_passed=True,
                affective_state="ENGAGED_FLOW",
            )
            db.add(sub)
            db.commit()
            uid = u.id
        finally:
            db.close()

        # Student submits 1 check-in
        self.c.post("/api/student/checkin", headers=s_hdr, json={"task_id": TASK1, "mood": 4, "perceived_difficulty": 2})

        # Student endpoint
        my_bh = self.c.get("/api/student/my-behavior", headers=s_hdr)
        self.assertEqual(my_bh.status_code, 200, my_bh.text)
        data = my_bh.json()
        self.assertEqual(data["submissions_count"], 1)
        self.assertEqual(data["metrics"]["self_reliance"]["score"], 80)
        self.assertEqual(data["metrics"]["edge_testing"]["score"], 100)
        self.assertEqual(data["metrics"]["debug_persistence"]["score"], 100)
        self.assertEqual(data["metrics"]["ai_integrity"]["score"], 100)
        self.assertEqual(data["metrics"]["reflection"]["score"], 100)
        self.assertGreaterEqual(data["average_score"], 70)

        # Student cannot view another student's profile via teacher endpoint
        self.assertEqual(self.c.get(f"/api/teacher/student-profile/{uid}", headers=s_hdr).status_code, 403)

        # Staff can view student profile
        st_bh = self.c.get(f"/api/teacher/student-profile/{uid}", headers=self.staff)
        self.assertEqual(st_bh.status_code, 200, st_bh.text)
        self.assertEqual(st_bh.json()["username"], "sv_bh1")

    def test_narrative_rules_cache_and_ai_fallback(self):
        sample = {
            "student_id": "sv_x",
            "student_name": "SV Test",
            "task_title": "Two Sum",
            "tests_passed_ratio": 1.0,
            "standard_tests_passed": 4,
            "standard_tests_total": 4,
            "custom_edge_tests_created": 0,
            "self_edit_ratio": 0.10,
            "ai_similarity": 0.90,
            "code_tracing_passed": False,
            "competency_tier": "DEVELOPING",
            "rubric_scores": {"D1": 2.0, "D2": 3.0, "D3": 3.0, "D4": 1.5, "D5": 2.5, "D6": 2.0},
        }
        brief = build_student_brief(sample)
        r = rules_narrative(brief)
        self.assertEqual(r["source"], "rules")
        self.assertIn("4/4", r["strengths"])
        self.assertIn("D1", r["improvements"])
        self.assertIn("D4", r["improvements"])

        with tempfile.TemporaryDirectory() as td:
            cache_dir = Path(td)
            fake_json = json.dumps({
                "strengths": "Đạt 100% test chuẩn.",
                "improvements": "Cần thêm test biên.",
                "recommendations": "Viết thêm 2 test biên.",
                "encouragement": "Tiếp tục phát huy!",
            }, ensure_ascii=False)
            with mock.patch("packages.common.llm_gateway.is_configured", return_value=True), \
                 mock.patch("packages.common.llm_gateway.chat", return_value=llm_gateway.LLMResult(
                     text=fake_json, provider="mock", model="m", latency_ms=10, fallback=False
                 )) as m_chat:
                n1 = generate_pedagogical_narrative(sample, allow_ai=True, cache_dir=cache_dir)
                self.assertEqual(n1["source"], "ai")
                self.assertEqual(n1["strengths"], "Đạt 100% test chuẩn.")
                # Second call hits memory/file cache -> chat not called again
                n2 = generate_pedagogical_narrative(sample, allow_ai=True, cache_dir=cache_dir)
                self.assertEqual(n2["source"], "ai")
                self.assertEqual(m_chat.call_count, 1)

        # PDF generation succeeds with embedded narrative
        pdf = generate_student_competency_pdf(sample)
        self.assertTrue(pdf.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
