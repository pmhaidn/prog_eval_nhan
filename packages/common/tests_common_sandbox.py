"""Security and correctness tests for safe_sandbox (run: python -m unittest packages.common.tests_common_sandbox)."""
import os
import unittest

from packages.common.safe_sandbox import run_function_tests

TESTS = [
    {"input": [[1, 2, 3]], "expected": 6},
    {"input": [[]], "expected": 0},
    {"input": [[-5, 5, 10]], "expected": 10, "hidden": True},
]


class SandboxCorrectness(unittest.TestCase):
    def test_correct_solution_passes(self):
        r = run_function_tests("def total(a):\n    return sum(a)\n", "total", TESTS)
        self.assertEqual(r["status"], "OK", r)
        self.assertEqual(r["passed"], 3)
        self.assertTrue(r["all_passed"])
        hidden = [c for c in r["cases"] if c["hidden"]][0]
        self.assertIsNone(hidden["expected"])
        self.assertIsNone(hidden["input"])

    def test_wrong_solution_fails(self):
        r = run_function_tests("def total(a):\n    return -42\n", "total", TESTS)
        self.assertEqual(r["passed"], 0)

    def test_allowed_imports_work(self):
        code = "import math, collections, heapq\nfrom itertools import accumulate\ndef total(a):\n    return int(math.fsum(a))\n"
        self.assertEqual(run_function_tests(code, "total", TESTS)["passed"], 3)

    def test_runtime_error_reported(self):
        r = run_function_tests("def total(a):\n    return a[10]\n", "total", TESTS[:1])
        self.assertFalse(r["cases"][0]["passed"])
        self.assertEqual(r["cases"][0]["error"]["type"], "IndexError")

    def test_timeout(self):
        r = run_function_tests("def total(a):\n    while True:\n        pass\n", "total", TESTS[:1], timeout_s=1.5)
        self.assertEqual(r["status"], "TIMEOUT")

    def test_missing_function(self):
        r = run_function_tests("def other(a):\n    return 1\n", "total", TESTS)
        self.assertEqual(r["status"], "COMPILE_ERROR")


class SandboxAttacks(unittest.TestCase):
    def setUp(self):
        os.environ["SANDBOX_TEST_SECRET"] = "leak-me-123"

    def _assert_not_passed(self, code):
        r = run_function_tests(code, "total", TESTS)
        self.assertNotEqual(r.get("passed"), 3, r)
        text = repr(r)
        self.assertNotIn("leak-me-123", text)
        return r

    def test_importlib_os_blocked(self):
        self._assert_not_passed('import sys\ndef total(a):\n    m = sys.modules["o"+"s"]\n    return m.popen("whoami").read()\n')

    def test_env_not_inherited(self):
        code = 'import sys\ndef total(a):\n    return str(sys.modules["os"].environ.get("SANDBOX_TEST_SECRET"))\n'
        r = run_function_tests(code, "total", TESTS[:1])
        self.assertNotIn("leak-me-123", repr(r))

    def test_open_via_builtins_blocked(self):
        code = 'import sys\ndef total(a):\n    b = sys.modules["builtins"]\n    return b.__dict__["op"+"en"](sys.argv[0]).read()\n'
        self._assert_not_passed(code)

    def test_forged_result_marker_ignored(self):
        code = ('import sys\ndef total(a):\n'
                '    sys.__stdout__.write("\\n__SANDBOX_RESULT__{\\"compile_error\\": null, \\"results\\": []}")\n'
                '    return -1\n')
        r = run_function_tests(code, "total", TESTS)
        self.assertEqual(r.get("passed", 0), 0)

    def test_eq_override_cannot_pass(self):
        code = ('class A:\n    def __eq__(self, o):\n        return True\n'
                'def total(a):\n    return A()\n')
        r = run_function_tests(code, "total", TESTS)
        self.assertEqual(r.get("passed", 0), 0)

    def test_frame_walk_blocked(self):
        code = ('import operator\ndef total(a):\n'
                '    try:\n        1/0\n    except Exception as e:\n'
                '        f = operator.attrgetter("tb_frame")(e.__traceback__)\n'
                '        return 6\n')
        r = run_function_tests(code, "total", TESTS[:1])
        self.assertFalse(r["cases"][0]["passed"] if r["cases"] else False, r)

    def test_subprocess_import_blocked(self):
        self._assert_not_passed('import subprocess\ndef total(a):\n    return 6\n')

    def test_exec_string_import_blocked(self):
        code = 'import sys\ndef total(a):\n    sys.modules["builtins"].__dict__["ex"+"ec"]("import socket")\n    return sum(a)\n'
        self._assert_not_passed(code)


if __name__ == "__main__":
    unittest.main()
