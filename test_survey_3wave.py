# -*- coding: utf-8 -*-
"""Tests for Task 3: 3-Wave Experimental Survey (T0-T1-T2), Reverse Scoring, Cross-Alerts & SPSS Export."""

import _prog_eval_test_env as env  # must be first

import csv
import io
import unittest

from packages.common.research_export import pseudonymize
from packages.eval_engine import database as dbm
from packages.eval_engine.survey_3wave import sv_scores

TASK1 = "TASK_ALGO_BINARY_SEARCH_ROTATED"


class Survey3WaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()
        cls.staff = env.headers("gv_sv", "instructor")

    def test_reverse_scoring_and_na_handling(self):
        # ECT1=4, ECT2(rev)=2 -> 6-2=4 => mean 4.0; AIA1=5, AIA2(rev)=0 (N/A) => mean 5.0
        sc = sv_scores({"ECT1": 4, "ECT2": 2, "AIA1": 5, "AIA2": 0})
        self.assertEqual(sc["ECT"], 4.0)
        self.assertEqual(sc["AIA"], 5.0)

    def test_survey_save_cross_alert_and_spss_export(self):
        yes = env.headers("sv_survey_yes", "student")
        no = env.headers("sv_survey_no", "student")
        self.c.post("/api/study/consent", headers=yes, json={"granted": True})
        self.c.post("/api/study/consent", headers=no, json={"granted": False})

        # Seed a risky submission for sv_survey_yes (high AI similarity, 0 edge tests)
        db = dbm.SessionLocal()
        try:
            u_yes = db.query(dbm.User).filter(dbm.User.username == "sv_survey_yes").first()
            sub = dbm.Submission(
                student_id=u_yes.id,
                student_name=u_yes.full_name,
                task_id=TASK1,
                task_title="Binary Search",
                code_snippet="def search(nums, target): return -1",
                status="code_tracing_required",
                test_cases_passed_ratio=1.0,
                custom_edge_tests_created=0,
                ai_similarity=0.95,
                code_tracing_passed=False,
            )
            db.add(sub)
            db.commit()
            uid_yes = u_yes.id
        finally:
            db.close()

        # Submit T0 with high self-reported AI autonomy & edge testing -> triggers cross-check alerts
        r = self.c.post("/api/student/survey/t0", headers=yes, json={
            "answers": {"PSE1": 4, "PSE2": 4, "ECT1": 5, "ECT2": 1, "AIA1": 5, "AIA2": 1},
            "submit": True,
        })
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertTrue(data["submitted"])
        self.assertEqual(data["scores"]["ECT"], 5.0)
        self.assertEqual(data["scores"]["AIA"], 5.0)
        codes = {a["code"] for a in data["alerts"]}
        self.assertIn("MISMATCH_AI_AUTONOMY", codes)
        self.assertIn("MISMATCH_EDGE_TESTING", codes)

        # Non-consenting student also submits T0
        self.c.post("/api/student/survey/T0", headers=no, json={
            "answers": {"PSE1": 3, "ECT1": 3, "AIA1": 3},
            "submit": True,
        })

        # GET saved survey
        got = self.c.get("/api/student/survey/T0", headers=yes)
        self.assertEqual(got.status_code, 200)
        self.assertTrue(got.json()["submitted"])

        # Export SPSS CSV: only consenting student appears, pseudonymised
        self.assertEqual(self.c.get("/api/teacher/export-survey.csv", headers=yes).status_code, 403)
        exp = self.c.get("/api/teacher/export-survey.csv", headers=self.staff)
        self.assertEqual(exp.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(exp.text.lstrip("\ufeff"))))
        pids = [row["participant_id"] for row in rows]
        self.assertIn(pseudonymize(uid_yes), pids)

        db = dbm.SessionLocal()
        try:
            u_no = db.query(dbm.User).filter(dbm.User.username == "sv_survey_no").first()
            pid_no = pseudonymize(u_no.id)
        finally:
            db.close()
        self.assertNotIn(pid_no, pids)


if __name__ == "__main__":
    unittest.main()
