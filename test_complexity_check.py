# -*- coding: utf-8 -*-
import unittest

import _prog_eval_test_env as env  # must be first

TASK2 = "TASK_ARRAY_TWO_SUM"


class TestComplexityCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()

    def test_two_sum_quadratic_triggers_complexity_warning_while_linear_does_not(self):
        h = env.headers("sv_cx01", "student")
        slow_code = (
            "def two_sum(nums, target):\n"
            "    n = len(nums)\n"
            "    for i in range(n):\n"
            "        for j in range(i + 1, n):\n"
            "            if nums[i] + nums[j] == target:\n"
            "                return [i, j]\n"
            "    return []\n"
        )
        r_slow = self.c.post("/api/sandbox/run-tests", headers=h, json={
            "task_id": TASK2, "code_snippet": slow_code, "language": "python", "custom_edge_tests": []
        })
        self.assertEqual(r_slow.status_code, 200, r_slow.text)
        ex_slow = r_slow.json()
        self.assertTrue(ex_slow["success"], ex_slow)
        self.assertEqual(ex_slow["test_cases_passed_ratio"], 1.0)
        self.assertIsNotNone(ex_slow.get("complexity_warning"), f"Expected complexity_warning, got {ex_slow}")
        self.assertTrue(any(sr.get("is_complexity_test") for sr in ex_slow["standard_results"]))

        fast_code = (
            "def two_sum(nums, target):\n"
            "    seen = {}\n"
            "    for i, x in enumerate(nums):\n"
            "        need = target - x\n"
            "        if need in seen:\n"
            "            return [seen[need], i]\n"
            "        seen[x] = i\n"
            "    return []\n"
        )
        r_fast = self.c.post("/api/sandbox/run-tests", headers=h, json={
            "task_id": TASK2, "code_snippet": fast_code, "language": "python", "custom_edge_tests": []
        })
        self.assertEqual(r_fast.status_code, 200, r_fast.text)
        ex_fast = r_fast.json()
        self.assertTrue(ex_fast["success"], ex_fast)
        self.assertEqual(ex_fast["test_cases_passed_ratio"], 1.0)
        self.assertIsNone(ex_fast.get("complexity_warning"))


if __name__ == "__main__":
    unittest.main()
