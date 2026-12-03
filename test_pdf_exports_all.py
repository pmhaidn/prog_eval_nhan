# -*- coding: utf-8 -*-
import unittest

import _prog_eval_test_env as env  # must be first


class TestPdfExportsAll(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()

    def test_student_and_teacher_pdf_reports(self):
        h_sv1 = env.headers("sv_pdf01", "student")
        h_sv2 = env.headers("sv_pdf02", "student")
        h_gv = env.headers("gv_pdf01", "teacher")

        sub_res = self.c.post("/api/sandbox/submit", headers=h_sv1, json={
            "task_id": "TASK_DP_CLIMB_STAIRS",
            "code_snippet": "def climb_stairs(n):\n    return n if n <= 2 else climb_stairs(n-1)+climb_stairs(n-2)\n",
            "language": "python",
            "custom_edge_tests": [
                {"input_args": {"n": 1}, "expected_output": 1, "edge_description": "n=1"},
                {"input_args": {"n": 5}, "expected_output": 8, "edge_description": "n=5"},
            ],
        })
        self.assertEqual(sub_res.status_code, 200, sub_res.text)
        sub_id = sub_res.json()["submission_id"]

        r_sub_own = self.c.get(f"/api/student/export-pdf/{sub_id}", headers=h_sv1)
        self.assertEqual(r_sub_own.status_code, 200)
        self.assertTrue(r_sub_own.content.startswith(b"%PDF-"))

        r_sub_other = self.c.get(f"/api/student/export-pdf/{sub_id}", headers=h_sv2)
        self.assertEqual(r_sub_other.status_code, 403)

        r_my_6d = self.c.get("/api/student/my-report.pdf", headers=h_sv1)
        self.assertEqual(r_my_6d.status_code, 200)
        self.assertTrue(r_my_6d.content.startswith(b"%PDF-"))

        r_tch_6d = self.c.get("/api/teacher/student-report/sv_pdf01.pdf", headers=h_gv)
        self.assertEqual(r_tch_6d.status_code, 200)
        self.assertTrue(r_tch_6d.content.startswith(b"%PDF-"))

        r_cls_pdf = self.c.get("/api/teacher/class-report.pdf", headers=h_gv)
        self.assertEqual(r_cls_pdf.status_code, 200)
        self.assertTrue(r_cls_pdf.content.startswith(b"%PDF-"))

        self.assertEqual(self.c.get("/api/teacher/class-report.pdf", headers=h_sv1).status_code, 403)


if __name__ == "__main__":
    unittest.main()
