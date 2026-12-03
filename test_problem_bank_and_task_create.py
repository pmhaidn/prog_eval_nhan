# -*- coding: utf-8 -*-
import unittest

import _prog_eval_test_env as env  # must be first


class TestProblemBankAndTaskCreate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = env.client()

    def test_six_seeded_tasks_with_multilang_boilerplates(self):
        h = env.headers("sv_pb01", "student")
        res = self.c.get("/api/tasks", headers=h)
        self.assertEqual(res.status_code, 200)
        tasks = res.json()
        ids = {t["id"] for t in tasks}
        for tid in (
            "TASK_ALGO_BINARY_SEARCH_ROTATED",
            "TASK_ARRAY_TWO_SUM",
            "TASK_DP_CLIMB_STAIRS",
            "TASK_DP_MAX_SUBARRAY",
            "TASK_DP_HOUSE_ROBBER",
            "TASK_ARRAY_SUBARRAY_SUM_K",
            "TASK_CP_ARRAY_SUM_STDIO",
        ):
            self.assertIn(tid, ids)
            from packages.eval_engine.code_tracing_engine import CodeTracingEngine
            self.assertTrue(CodeTracingEngine.PREDEFINED_CHALLENGES.get(tid), f"Missing tracing challenge for {tid}")

        d_climb = self.c.get("/api/tasks/TASK_DP_CLIMB_STAIRS", headers=h).json()
        self.assertIn("int climb_stairs(int n)", d_climb["boilerplates"]["cpp"])
        self.assertIn("public int climb_stairs(int n)", d_climb["boilerplates"]["java"])

        d_kadane = self.c.get("/api/tasks/TASK_DP_MAX_SUBARRAY", headers=h).json()
        self.assertIn("int max_subarray(vector<int>& nums)", d_kadane["boilerplates"]["cpp"])
        self.assertIn("public int max_subarray(int[] nums)", d_kadane["boilerplates"]["java"])

    def test_teacher_can_create_task_and_student_forbidden(self):
        h_sv = env.headers("sv_pb02", "student")
        h_gv = env.headers("gv_pb01", "teacher")
        payload = {
            "title": "Tìm phần tử lớn nhất trong mảng",
            "category": "Mảng cơ bản",
            "difficulty": "Easy",
            "function_name": "find_max",
            "description": "Trả về giá trị lớn nhất trong mảng số nguyên nums.",
            "input_format": "nums: List[int]",
            "output_format": "int",
            "constraints": "1 <= len(nums) <= 1000",
            "boilerplate_code": "def find_max(nums: list) -> int:\n    pass\n",
            "reference_solution": "def find_max(nums: list) -> int:\n    return max(nums)\n",
            "standard_test_cases": [
                {"input_args": {"nums": [1, 5, 3]}, "expected_output": 5, "hidden": False},
                {"input_args": {"nums": [-10, -2]}, "expected_output": -2, "hidden": True},
            ],
        }
        r_forb = self.c.post("/api/teacher/tasks", headers=h_sv, json=payload)
        self.assertEqual(r_forb.status_code, 403)

        r_ok = self.c.post("/api/teacher/tasks", headers=h_gv, json=payload)
        self.assertEqual(r_ok.status_code, 200, r_ok.text)
        tid = r_ok.json()["id"]

        run_res = self.c.post("/api/sandbox/run-tests", headers=h_sv, json={
            "task_id": tid,
            "code_snippet": "def find_max(nums):\n    return max(nums)\n",
            "language": "python",
            "custom_edge_tests": [],
        })
        self.assertEqual(run_res.status_code, 200)
        self.assertEqual(run_res.json()["test_cases_passed_ratio"], 1.0)

        list_res = self.c.get("/api/teacher/tasks", headers=h_gv)
        self.assertEqual(list_res.status_code, 200)
        self.assertTrue(any(t["id"] == tid for t in list_res.json()))

        upd_payload = {**payload, "title": "Tìm phần tử lớn nhất (đã sửa)", "difficulty": "Medium"}
        upd_res = self.c.put(f"/api/teacher/tasks/{tid}", headers=h_gv, json=upd_payload)
        self.assertEqual(upd_res.status_code, 200)

        del_res = self.c.delete(f"/api/teacher/tasks/{tid}", headers=h_gv)
        self.assertEqual(del_res.status_code, 200)
        after_del = self.c.get("/api/teacher/tasks", headers=h_gv).json()
        self.assertFalse(any(t["id"] == tid for t in after_del))


if __name__ == "__main__":
    unittest.main()
