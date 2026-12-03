# -*- coding: utf-8 -*-
"""Tests for Task 4 (skill_mastery.py) and Task 5 (learner_profile.py)."""

import _prog_eval_test_env as env  # must be first

import unittest

from packages.eval_engine import database as dbm
from packages.eval_engine.skill_mastery import skill_norm, skills_progress, update_skill_mastery

TASK1 = "TASK_ALGO_BINARY_SEARCH_ROTATED"
GOOD_SEARCH = "def search(nums, target):\n    for i, n in enumerate(nums):\n        if n == target:\n            return i\n    return -1\n"
EDGES = [
    {"input_args": {"nums": [], "target": 5}, "expected_output": -1, "edge_description": "rỗng"},
    {"input_args": {"nums": [5], "target": 5}, "expected_output": 0, "edge_description": "1 phần tử"},
]


class MasteryAndProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()
        cls.staff = env.headers("gv_mp", "instructor")

    def test_skill_mastery_leitner_progression(self):
        self.assertEqual(skill_norm("Chủ đề 2: Binary Search"), "Binary Search")
        db = dbm.SessionLocal()
        try:
            r1 = update_skill_mastery(db, "u_m1", "Binary Search", passed_standard=True, edge_tests_valid=2)
            self.assertEqual(r1["leitner_box"], 1)
            self.assertGreater(r1["mastery_prob"], 0.35)
            r2 = update_skill_mastery(db, "u_m1", "Binary Search", passed_standard=False, edge_tests_valid=0)
            self.assertEqual(r2["leitner_box"], 0)
            prog = skills_progress(db, "u_m1")
            self.assertEqual(len(prog["skills"]), 1)
        finally:
            db.close()

    def test_profile_6d_model_and_auto_complete_assignment(self):
        s_hdr = env.headers("sv_mp1", "student")
        # Save student profile
        rp = self.c.post("/api/student/profile", headers=s_hdr, json={
            "goal": "mastery", "pace": "normal", "when_stuck": "trace", "daily_min": 45, "motivation": 4, "note": "Cố gắng!"
        })
        self.assertEqual(rp.status_code, 200, rp.text)
        self.assertEqual(rp.json()["goal"], "mastery")

        db = dbm.SessionLocal()
        try:
            uid = db.query(dbm.User).filter(dbm.User.username == "sv_mp1").first().id
        finally:
            db.close()

        # Teacher assigns an edge_case_drill
        ra = self.c.post("/api/teacher/adapt-assign", headers=self.staff, json={
            "student_id": uid, "task_id": TASK1, "action_type": "edge_case_drill", "reason": "Cần thêm test biên"
        })
        self.assertEqual(ra.status_code, 200, ra.text)
        self.assertEqual(ra.json()["status"], "pending")

        # Student submits good solution with 2 edge tests -> updates mastery & auto-completes assignment
        sub = self.c.post("/api/sandbox/submit", headers=s_hdr, json={
            "task_id": TASK1, "code_snippet": GOOD_SEARCH, "custom_edge_tests": EDGES
        })
        self.assertEqual(sub.status_code, 200, sub.text)

        # Check learner model 6D (teacher view)
        self.assertEqual(self.c.get(f"/api/teacher/learner-model/{uid}", headers=s_hdr).status_code, 403)
        lm = self.c.get(f"/api/teacher/learner-model/{uid}", headers=self.staff)
        self.assertEqual(lm.status_code, 200, lm.text)
        body = lm.json()
        self.assertEqual(len(body["dimensions"]), 6)
        self.assertEqual(body["assignments"][0]["status"], "completed")

        # Student skills endpoint
        sk = self.c.get("/api/student/skills", headers=s_hdr)
        self.assertEqual(sk.status_code, 200)
        self.assertGreaterEqual(len(sk.json()["skills"]), 1)
        self.assertIsNotNone(sk.json()["recommended_task"])

    def test_control_group_receives_no_recommendation(self):
        ctrl = env.headers("sv_mp_ctrl", "student")
        db = dbm.SessionLocal()
        try:
            uid = db.query(dbm.User).filter(dbm.User.username == "sv_mp_ctrl").first().id
        finally:
            db.close()
        c_res = self.c.post("/api/study/courses", headers=self.staff, json={"code": "MP-C", "name": "Control Course"})
        cid = c_res.json()["id"]
        self.c.post("/api/study/enrollments", headers=self.staff, json={
            "course_id": cid, "user_id": uid, "study_group": "CONTROL", "experiment_round": 1
        })
        sk = self.c.get("/api/student/skills", headers=ctrl)
        self.assertEqual(sk.status_code, 200)
        self.assertIsNone(sk.json()["recommended_task"])


if __name__ == "__main__":
    unittest.main()
