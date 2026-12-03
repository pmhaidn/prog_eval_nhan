# -*- coding: utf-8 -*-
import unittest

import _prog_eval_test_env as env  # must be first

TASK_STDIO = "TASK_CP_ARRAY_SUM_STDIO"


class TestStdioMode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()

    def test_stdio_task_metadata_and_boilerplates(self):
        h = env.headers("sv_io01", "student")
        r = self.c.get(f"/api/tasks/{TASK_STDIO}", headers=h)
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d["io_mode"], "stdio")
        self.assertIn("cin", d["boilerplates"]["cpp"])
        self.assertIn("Scanner", d["boilerplates"]["java"])

    def test_stdio_python_execution_and_edge_validation(self):
        h = env.headers("sv_io02", "student")
        code = (
            "n = int(input().strip())\n"
            "arr = list(map(int, input().split())) if n > 0 else []\n"
            "print(sum(arr[:n]))\n"
        )
        res = self.c.post("/api/sandbox/run-tests", headers=h, json={
            "task_id": TASK_STDIO,
            "code_snippet": code,
            "language": "python",
            "custom_edge_tests": [
                {"input_args": {"stdin": "3\n10 20 30"}, "expected_output": "60", "edge_description": "3 so duong"},
                {"input_args": {"stdin": "2\n-5 5"}, "expected_output": "0", "edge_description": "tong bang 0"},
            ],
        })
        self.assertEqual(res.status_code, 200, res.text)
        ex = res.json()
        self.assertTrue(ex["success"], ex)
        self.assertEqual(ex["test_cases_passed_ratio"], 1.0)
        self.assertEqual(ex["custom_edge_tests_created"], 2)
        self.assertEqual(ex["edge_tests_passed_ratio"], 1.0)

    def test_stdio_python_blocks_os_import(self):
        h = env.headers("sv_io03", "student")
        res = self.c.post("/api/sandbox/run-tests", headers=h, json={
            "task_id": TASK_STDIO,
            "code_snippet": "import os\nprint(0)\n",
            "language": "python",
            "custom_edge_tests": [],
        })
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["success"])


if __name__ == "__main__":
    unittest.main()
