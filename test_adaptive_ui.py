# -*- coding: utf-8 -*-
import unittest

import _prog_eval_test_env as env  # must be first


class TestAdaptiveAssignmentsAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()

    def test_teacher_assigns_and_student_receives_assignment(self):
        h_sv = env.headers("sv_adp01", "student")
        h_gv = env.headers("gv_adp01", "teacher")

        res = self.c.post("/api/teacher/adapt-assign", headers=h_gv, json={
            "student_id": "sv_adp01",
            "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "action_type": "edge_case_drill",
            "reason": "Luyện thêm test biên mảng rỗng và 1 phần tử.",
        })
        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.json()["success"])

        stu_res = self.c.get("/api/student/assignments", headers=h_sv)
        self.assertEqual(stu_res.status_code, 200, stu_res.text)
        asgs = stu_res.json()["assignments"]
        self.assertTrue(any(a["action_type"] == "edge_case_drill" and a["status"] == "pending" for a in asgs))


if __name__ == "__main__":
    unittest.main()
