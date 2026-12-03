# -*- coding: utf-8 -*-
"""Tests for multi-language support (Python, C++, Java)."""

import _prog_eval_test_env as env  # must be first

import shutil
import unittest
from unittest import mock

from packages.eval_engine import database as dbm
from packages.eval_engine.multi_lang_sandbox import static_check_compiled

TASK1 = "TASK_ALGO_BINARY_SEARCH_ROTATED"

JAVA_SEARCH = """
class Solution {
    public int search(int[] nums, int target) {
        int l = 0, r = nums.length - 1;
        while (l <= r) {
            int m = (l + r) >>> 1;
            if (nums[m] == target) return m;
            if (nums[l] <= nums[m]) {
                if (nums[l] <= target && target < nums[m]) r = m - 1;
                else l = m + 1;
            } else {
                if (nums[m] < target && target <= nums[r]) l = m + 1;
                else r = m - 1;
            }
        }
        return -1;
    }
}
"""

CPP_SEARCH = """
class Solution {
public:
    int search(vector<int>& nums, int target) {
        int l = 0, r = (int)nums.size() - 1;
        while (l <= r) {
            int m = l + (r - l) / 2;
            if (nums[m] == target) return m;
            if (nums[l] <= nums[m]) {
                if (nums[l] <= target && target < nums[m]) r = m - 1;
                else l = m + 1;
            } else {
                if (nums[m] < target && target <= nums[r]) l = m + 1;
                else r = m - 1;
            }
        }
        return -1;
    }
};
"""

EDGES = [
    {"input_args": {"nums": [], "target": 5}, "expected_output": -1, "edge_description": "rỗng"},
    {"input_args": {"nums": [5], "target": 5}, "expected_output": 0, "edge_description": "1 phần tử"},
]


class MultiLangTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()

    def test_task_returns_all_boilerplates(self):
        h = env.headers("sv_ml0", "student")
        r = self.c.get(f"/api/tasks/{TASK1}", headers=h)
        self.assertEqual(r.status_code, 200)
        bp = r.json()["boilerplates"]
        self.assertIn("python", bp)
        self.assertIn("cpp", bp)
        self.assertIn("java", bp)

    def test_compiled_security_static_checks(self):
        self.assertIsNotNone(static_check_compiled('#include <fstream>\nclass Solution{};', "cpp"))
        self.assertIsNotNone(static_check_compiled('class Solution { void f(){ Runtime.getRuntime(); } }', "java"))
        self.assertIsNone(static_check_compiled(CPP_SEARCH, "cpp"))
        self.assertIsNone(static_check_compiled(JAVA_SEARCH, "java"))

    @unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "JDK not installed")
    def test_java_real_execution_and_submit(self):
        h = env.headers("sv_java", "student")
        res = self.c.post("/api/sandbox/submit", headers=h, json={
            "task_id": TASK1, "code_snippet": JAVA_SEARCH, "language": "java", "custom_edge_tests": EDGES
        })
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertTrue(body["execution"]["success"], body["execution"])
        self.assertEqual(body["execution"]["test_cases_passed_ratio"], 1.0)
        self.assertEqual(body["execution"]["custom_edge_tests_created"], 2)

        db = dbm.SessionLocal()
        try:
            sub = db.query(dbm.Submission).filter(dbm.Submission.id == body["submission_id"]).first()
            self.assertEqual(sub.language, "java")
        finally:
            db.close()

    def test_cpp_security_rejected_by_api(self):
        h = env.headers("sv_cpp_sec", "student")
        res = self.c.post("/api/sandbox/run-tests", headers=h, json={
            "task_id": TASK1,
            "code_snippet": '#include <cstdlib>\nclass Solution{public:int search(vector<int>&a,int t){system("ls");return -1;}};',
            "language": "cpp",
            "custom_edge_tests": [],
        })
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["success"])
        self.assertEqual(res.json()["error_type"], "SecurityViolation")


if __name__ == "__main__":
    unittest.main()
