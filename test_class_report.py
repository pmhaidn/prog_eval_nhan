# -*- coding: utf-8 -*-
"""Tests for Task 6: Class & Experiment Group Report + Pseudonymised CSV Export."""

import _prog_eval_test_env as env  # must be first

import csv
import io
import json
import unittest

from packages.common.research_export import pseudonymize
from packages.eval_engine import database as dbm

TASK1 = "TASK_ALGO_BINARY_SEARCH_ROTATED"


class ClassReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()
        cls.staff = env.headers("gv_cr", "instructor")

    def test_class_report_grouping_and_export(self):
        exp_h = env.headers("sv_cr_exp", "student")
        ctrl_h = env.headers("sv_cr_ctrl", "student")
        self.c.post("/api/study/consent", headers=exp_h, json={"granted": True})
        self.c.post("/api/study/consent", headers=ctrl_h, json={"granted": False})

        c_res = self.c.post("/api/study/courses", headers=self.staff, json={"code": "CR-101", "name": "Algo CR"})
        cid = c_res.json()["id"]

        db = dbm.SessionLocal()
        try:
            u_exp = db.query(dbm.User).filter(dbm.User.username == "sv_cr_exp").first()
            u_ctrl = db.query(dbm.User).filter(dbm.User.username == "sv_cr_ctrl").first()
            uid_exp, uid_ctrl = u_exp.id, u_ctrl.id
            db.add(dbm.Submission(
                student_id=uid_exp, student_name=u_exp.full_name, task_id=TASK1, task_title="Binary Search",
                code_snippet="def search(a,b): return -1", course_id=cid, study_group="EXPERIMENTAL",
                test_cases_passed_ratio=1.0, custom_edge_tests_created=3,
                rubric_scores=json.dumps({"D1": 3.5, "D2": 3.5, "D3": 3.5, "D4": 3.5, "D5": 3.5, "D6": 3.5}),
            ))
            db.add(dbm.Submission(
                student_id=uid_ctrl, student_name=u_ctrl.full_name, task_id=TASK1, task_title="Binary Search",
                code_snippet="def search(a,b): return 0", course_id=cid, study_group="CONTROL",
                test_cases_passed_ratio=0.5, custom_edge_tests_created=0,
                rubric_scores=json.dumps({"D1": 2.0, "D2": 2.0, "D3": 2.0, "D4": 2.0, "D5": 2.0, "D6": 2.0}),
            ))
            db.commit()
        finally:
            db.close()

        self.c.post("/api/study/enrollments", headers=self.staff, json={"course_id": cid, "user_id": uid_exp, "study_group": "EXPERIMENTAL"})
        self.c.post("/api/study/enrollments", headers=self.staff, json={"course_id": cid, "user_id": uid_ctrl, "study_group": "CONTROL"})

        # Student forbidden
        self.assertEqual(self.c.get("/api/teacher/class-report", headers=exp_h).status_code, 403)

        # Staff class report
        rep = self.c.get(f"/api/teacher/class-report?course_id={cid}", headers=self.staff)
        self.assertEqual(rep.status_code, 200, rep.text)
        body = rep.json()
        self.assertEqual(body["summary"]["experimental"]["students_count"], 1)
        self.assertEqual(body["summary"]["control"]["students_count"], 1)
        self.assertEqual(body["summary"]["experimental"]["avg_rubric_score"], 3.5)
        self.assertEqual(body["summary"]["control"]["avg_rubric_score"], 2.0)

        # CSV export respects consent & pseudonymises
        csv_res = self.c.get(f"/api/teacher/class-report.csv?course_id={cid}", headers=self.staff)
        self.assertEqual(csv_res.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(csv_res.text.lstrip("\ufeff"))))
        pids = [r["participant_id"] for r in rows]
        self.assertIn(pseudonymize(uid_exp), pids)
        self.assertNotIn(pseudonymize(uid_ctrl), pids)


if __name__ == "__main__":
    unittest.main()
