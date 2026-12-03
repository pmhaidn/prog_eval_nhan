# -*- coding: utf-8 -*-
import csv
import io
import unittest

import _prog_eval_test_env as env  # must be first

from packages.eval_engine.rubric_evaluator import RubricEvaluator

TASK1 = "TASK_ALGO_BINARY_SEARCH_ROTATED"


class TestPedagogicalExplanation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()

    def test_rubric_d2_bonus_and_evidence(self):
        base = RubricEvaluator.evaluate(
            code_str="def search(nums, target): return -1",
            test_passed_ratio=1.0,
            custom_edge_count=2,
            edge_passed_ratio=1.0,
            execution_time_ms=10.0,
            pedagogical_explanation="",
        )
        with_expl = RubricEvaluator.evaluate(
            code_str="def search(nums, target): return -1",
            test_passed_ratio=1.0,
            custom_edge_count=2,
            edge_passed_ratio=1.0,
            execution_time_ms=10.0,
            pedagogical_explanation="Dung tim kiem nhi phan O(log N) chia doi mang xoay vong, giang giai bang vi du truc quan.",
        )
        self.assertGreater(with_expl["domain_scores"]["D2"], base["domain_scores"]["D2"])
        self.assertEqual(with_expl["domain_scores"]["D2"], 4.0)
        self.assertTrue(with_expl["evidence"]["D2"]["has_pedagogical_explanation"])
        self.assertGreater(with_expl["evidence"]["D2"]["explanation_chars"], 30)

    def test_submit_detail_spss_and_pdf_include_explanation(self):
        h_sv = env.headers("sv_pe01", "student")
        c_res = self.c.post("/api/study/consent", headers=h_sv, json={"granted": True})
        self.assertEqual(c_res.status_code, 200, c_res.text)
        expl = "Ma gia: left=0, right=len-1; moi buoc chon mid va xac dinh nua da sap xep. Do phuc tap O(log N)."
        res = self.c.post("/api/sandbox/submit", headers=h_sv, json={
            "task_id": TASK1,
            "code_snippet": "def search(nums, target):\n    l, r = 0, len(nums) - 1\n    while l <= r:\n        m = (l + r) // 2\n        if nums[m] == target: return m\n        if nums[l] <= nums[m]:\n            if nums[l] <= target < nums[m]: r = m - 1\n            else: l = m + 1\n        else:\n            if nums[m] < target <= nums[r]: l = m + 1\n            else: r = m - 1\n    return -1\n",
            "language": "python",
            "custom_edge_tests": [
                {"input_args": {"nums": [], "target": 1}, "expected_output": -1, "edge_description": "empty"},
                {"input_args": {"nums": [5], "target": 5}, "expected_output": 0, "edge_description": "single"},
            ],
            "pedagogical_explanation": expl,
        })
        self.assertEqual(res.status_code, 200, res.text)
        sub_id = res.json()["submission_id"]

        h_gv = env.headers("gv_pe01", "teacher")
        detail = self.c.get(f"/api/teacher/submissions/{sub_id}", headers=h_gv)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["pedagogical_explanation"], expl)

        csv_res = self.c.get("/api/teacher/export-spss", headers=h_gv)
        self.assertEqual(csv_res.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(csv_res.text.lstrip("\ufeff"))))
        matched = [r for r in rows if r["submission_id"] == sub_id]
        self.assertEqual(len(matched), 1)
        self.assertIn(matched[0]["has_explanation"], ("True", "1", "true"))
        self.assertEqual(int(matched[0]["explanation_len"]), len(expl))

        pdf_res = self.c.get(f"/api/teacher/export-pdf/{sub_id}", headers=h_gv)
        self.assertEqual(pdf_res.status_code, 200)
        self.assertTrue(pdf_res.content.startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
