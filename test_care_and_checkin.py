# -*- coding: utf-8 -*-
"""Tests for Student Micro Check-in, Teacher Care Board, Care Notes, and Check-in SPSS Export."""

import _prog_eval_test_env as env  # must be first

import csv
import io
import unittest

from packages.common.research_export import pseudonymize
from packages.eval_engine import database as dbm

TASK1 = "TASK_ALGO_BINARY_SEARCH_ROTATED"


class CareAndCheckinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()
        cls.staff = env.headers("gv_care", "instructor")

    def test_student_checkin_and_isolation(self):
        s1 = env.headers("sv_chk1", "student")
        s2 = env.headers("sv_chk2", "student")

        # Invalid mood rejected
        bad = self.c.post("/api/student/checkin", headers=s1, json={"task_id": TASK1, "mood": 9})
        self.assertEqual(bad.status_code, 422)

        # Valid check-in saved
        ok = self.c.post("/api/student/checkin", headers=s1, json={
            "task_id": TASK1, "mood": 2, "perceived_difficulty": 3, "note": "Bí ở điều kiện biên"
        })
        self.assertEqual(ok.status_code, 200, ok.text)
        data = ok.json()
        self.assertEqual(data["mood"], 2)
        self.assertEqual(data["mood_label"], "Bối rối")
        self.assertEqual(data["difficulty_label"], "Khó")

        # Student only sees their own check-ins
        mine1 = self.c.get("/api/student/checkins", headers=s1).json()
        mine2 = self.c.get("/api/student/checkins", headers=s2).json()
        self.assertTrue(any(r["note"] == "Bí ở điều kiện biên" for r in mine1))
        self.assertFalse(any(r["note"] == "Bí ở điều kiện biên" for r in mine2))

    def test_care_board_prioritization_and_notes(self):
        s_risk = env.headers("sv_risk", "student")
        # Student cannot access teacher care board
        self.assertEqual(self.c.get("/api/teacher/care-board", headers=s_risk).status_code, 403)

        # Create a submission with FRUSTRATED_STUCK + high AI similarity + low mood check-in
        db = dbm.SessionLocal()
        try:
            u = db.query(dbm.User).filter(dbm.User.username == "sv_risk").first()
            sub = dbm.Submission(
                student_id=u.id,
                student_name=u.full_name,
                task_id=TASK1,
                task_title="Binary Search",
                code_snippet="def search(nums, target): return -1",
                status="code_tracing_required",
                test_cases_passed_ratio=0.5,
                custom_edge_tests_created=0,
                ai_similarity=0.92,
                code_tracing_passed=False,
                affective_state="FRUSTRATED_STUCK",
                debug_duration_sec=200.0,
            )
            db.add(sub)
            db.commit()
            risk_uid = u.id
        finally:
            db.close()

        self.c.post("/api/student/checkin", headers=s_risk, json={
            "task_id": TASK1, "mood": 1, "perceived_difficulty": 3, "note": "Rất nản"
        })

        board = self.c.get("/api/teacher/care-board", headers=self.staff)
        self.assertEqual(board.status_code, 200, board.text)
        rows = board.json()["rows"]
        row = next(r for r in rows if r["student_id"] == risk_uid)
        self.assertEqual(row["level"], "red")
        self.assertFalse(row["cared"])
        self.assertGreaterEqual(row["points"], 4.0)
        self.assertTrue(any("Bế tắc" in w for w in row["why"]))
        self.assertTrue(any("lệ thuộc AI" in w for w in row["why"]))

        # Staff records a care note
        res = self.c.post("/api/teacher/care-notes", headers=self.staff, json={
            "student_id": risk_uid, "kind": "meet", "note": "Đã kèm 1-1 phần điều kiện biên"
        })
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["risk_level_at_note"], "red")

        board2 = self.c.get("/api/teacher/care-board", headers=self.staff).json()
        row2 = next(r for r in board2["rows"] if r["student_id"] == risk_uid)
        self.assertTrue(row2["cared"])
        self.assertEqual(row2["latest_note"]["note"], "Đã kèm 1-1 phần điều kiện biên")

    def test_export_checkins_respects_consent_and_pseudonymises(self):
        yes = env.headers("sv_chk_yes", "student")
        no = env.headers("sv_chk_no", "student")
        self.c.post("/api/study/consent", headers=yes, json={"granted": True})
        self.c.post("/api/study/consent", headers=no, json={"granted": False})

        self.c.post("/api/student/checkin", headers=yes, json={"task_id": TASK1, "mood": 4, "note": "Rất hay"})
        self.c.post("/api/student/checkin", headers=no, json={"task_id": TASK1, "mood": 1, "note": "Ẩn danh không đồng ý"})

        resp = self.c.get("/api/teacher/export-checkins.csv", headers=self.staff)
        self.assertEqual(resp.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(resp.text.lstrip("\ufeff"))))
        notes = [r["note"] for r in rows]
        self.assertIn("Rất hay", notes)
        self.assertNotIn("Ẩn danh không đồng ý", notes)

        db = dbm.SessionLocal()
        try:
            u_yes = db.query(dbm.User).filter(dbm.User.username == "sv_chk_yes").first()
            pid_yes = pseudonymize(u_yes.id)
        finally:
            db.close()
        self.assertTrue(any(r["participant_id"] == pid_yes for r in rows))


if __name__ == "__main__":
    unittest.main()
