# -*- coding: utf-8 -*-
"""
PROGRAMMING CODE SANDBOX
Module thực thi và kiểm thử mã nguồn Python an toàn trong môi trường sandbox cô lập.
Hỗ trợ kiểm tra AST bảo mật, đo lường thời gian (ms), bộ nhớ (KB) và chạy song song
bộ test case chuẩn cùng bộ test biên (Custom Edge Cases).

NCS Nguyễn Trọng Nhân - Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử
"""

import ast
import json
import os
import sys
import time
import tempfile
import subprocess
from typing import Dict, Any, List, Optional, Tuple


class CodeSandboxSecurityError(Exception):
    pass


class ProgrammingCodeSandbox:
    """
    Sandbox kiểm tra an toàn AST và thực thi mã Python tự động.
    """

    FORBIDDEN_MODULES = {
        "os", "sys", "subprocess", "shutil", "socket", "requests",
        "urllib", "http", "ftplib", "pty", "posix", "nt", "ctypes", "winreg"
    }

    FORBIDDEN_CALLS = {
        "exec", "eval", "__import__", "compile", "globals", "locals",
        "open", "breakpoint", "exit", "quit"
    }

    def __init__(self, timeout_seconds: float = 3.0, python_path: Optional[str] = None):
        self.timeout_seconds = timeout_seconds
        self.python_path = python_path or sys.executable

    def analyze_ast_security(self, code_str: str) -> Optional[str]:
        """
        Rà soát mã độc bằng AST trước khi cho phép chạy trong sandbox.
        """
        try:
            tree = ast.parse(code_str)
        except SyntaxError as e:
            return f"Lỗi cú pháp (SyntaxError) tại dòng {e.lineno}: {e.msg}"

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_pkg = alias.name.split('.')[0]
                    if root_pkg in self.FORBIDDEN_MODULES:
                        return f"Cảnh báo bảo mật AST: Thư viện '{alias.name}' bị hạn chế trong môi trường sandbox."
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    root_pkg = node.module.split('.')[0]
                    if root_pkg in self.FORBIDDEN_MODULES:
                        return f"Cảnh báo bảo mật AST: Thư viện '{node.module}' bị hạn chế trong môi trường sandbox."
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    if node.func.id == "input":
                        return "Quy ước làm bài: Hệ thống chấm bài tự động qua lời gọi hàm (Function Calls). Vui lòng không dùng lệnh input(), hãy dùng tham số hàm và trả về kết quả bằng lệnh return."
                    elif node.func.id in self.FORBIDDEN_CALLS:
                        return f"Cảnh báo bảo mật AST: Không được phép gọi hàm '{node.func.id}()' trong sandbox."

        return None

    def execute_and_test(
        self,
        student_code: str,
        standard_tests: List[Dict[str, Any]],
        custom_edge_tests: Optional[List[Dict[str, Any]]] = None,
        function_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Thực thi mã nguồn với cả bộ test chuẩn và bộ test biên tự tạo.
        """
        custom_edge_tests = custom_edge_tests or []

        # 1. Kiểm tra an toàn tĩnh AST
        sec_err = self.analyze_ast_security(student_code)
        if sec_err:
            return {
                "success": False,
                "error_type": "SecurityViolation" if "bảo mật" in sec_err else "SyntaxError",
                "message": sec_err,
                "execution_time_ms": 0.0,
                "memory_kb": 0.0,
                "standard_tests_passed": 0,
                "standard_tests_total": len(standard_tests),
                "test_cases_passed_ratio": 0.0,
                "custom_edge_tests_created": len(custom_edge_tests),
                "edge_tests_passed": 0,
                "edge_tests_total": len(custom_edge_tests),
                "edge_tests_passed_ratio": 0.0,
                "standard_results": [],
                "edge_results": []
            }

        # 2. Chuẩn bị danh sách test case
        all_test_payload = {
            "function_name": function_name,
            "standard_tests": standard_tests,
            "edge_tests": custom_edge_tests
        }

        # 3. Tạo runner wrapper script thực thi an toàn
        harness_code = f"""# -*- coding: utf-8 -*-
import json
import time
import sys
import tracemalloc

# Student Code
{student_code}

def normalize_val(v):
    if isinstance(v, (list, tuple)):
        return [normalize_val(x) for x in v]
    if isinstance(v, float):
        return round(v, 6)
    return v

def run_suite(tests, fn_name, is_edge=False):
    results = []
    passed_count = 0
    fn = globals().get(fn_name)
    if not fn or not callable(fn):
        return results, 0, f"Hàm '{{fn_name}}' chưa được định nghĩa trong bài làm."

    for idx, tc in enumerate(tests):
        raw_inp = tc.get("input_args", tc.get("inputs", []))
        expected = tc.get("expected_output", tc.get("expected"))
        edge_desc = tc.get("edge_description", "")

        # Unpack arguments
        if isinstance(raw_inp, dict):
            args = []
            kwargs = raw_inp
        elif isinstance(raw_inp, list):
            args = raw_inp
            kwargs = {{}}
        else:
            args = [raw_inp]
            kwargs = {{}}

        t0 = time.perf_counter()
        tc_passed = False
        actual_val = None
        err_msg = None

        try:
            actual_val = fn(*args, **kwargs)
            if normalize_val(actual_val) == normalize_val(expected):
                tc_passed = True
                passed_count += 1
            else:
                tc_passed = False
        except Exception as e:
            err_msg = f"{{type(e).__name__}}: {{str(e)}}"
            tc_passed = False

        duration_ms = round((time.perf_counter() - t0) * 1000, 3)
        results.append({{
            "test_index": idx + 1,
            "is_edge": is_edge,
            "edge_description": edge_desc,
            "input_args": raw_inp,
            "expected_output": expected,
            "actual_output": actual_val if err_msg is None else None,
            "passed": tc_passed,
            "execution_time_ms": duration_ms,
            "error_message": err_msg
        }})
    return results, passed_count, None

if __name__ == '__main__':
    with open('test_input.json', 'r', encoding='utf-8') as f:
        config = json.load(f)

    fn_name = config.get("function_name")
    std_tests = config.get("standard_tests", [])
    edge_tests = config.get("edge_tests", [])

    tracemalloc.start()
    t_start = time.perf_counter()

    std_res, std_pass, fn_err = run_suite(std_tests, fn_name, is_edge=False)
    edge_res, edge_pass, edge_err = run_suite(edge_tests, fn_name, is_edge=True)

    t_total_ms = round((time.perf_counter() - t_start) * 1000, 2)
    current_mem, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    out_data = {{
        "success": True,
        "function_error": fn_err or edge_err,
        "execution_time_ms": t_total_ms,
        "memory_kb": round(peak_mem / 1024, 2),
        "standard_tests_passed": std_pass,
        "standard_tests_total": len(std_tests),
        "test_cases_passed_ratio": round(std_pass / len(std_tests), 4) if std_tests else 1.0,
        "custom_edge_tests_created": len(edge_tests),
        "edge_tests_passed": edge_pass,
        "edge_tests_total": len(edge_tests),
        "edge_tests_passed_ratio": round(edge_pass / len(edge_tests), 4) if edge_tests else 0.0,
        "standard_results": std_res,
        "edge_results": edge_res
    }}

    with open('test_output.json', 'w', encoding='utf-8') as f:
        json.dump(out_data, f, ensure_ascii=False)
"""

        with tempfile.TemporaryDirectory() as tmpdir:
            script_path = os.path.join(tmpdir, "solution_runner.py")
            input_file = os.path.join(tmpdir, "test_input.json")
            output_file = os.path.join(tmpdir, "test_output.json")

            with open(script_path, "w", encoding="utf-8") as f:
                f.write(harness_code)

            with open(input_file, "w", encoding="utf-8") as f:
                json.dump(all_test_payload, f, ensure_ascii=False)

            try:
                proc = subprocess.run(
                    [self.python_path, script_path],
                    cwd=tmpdir,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_seconds
                )
            except subprocess.TimeoutExpired:
                return {
                    "success": False,
                    "error_type": "TimeoutExpired",
                    "message": f"Quá thời gian thực thi (Time Limit Exceeded > {self.timeout_seconds}s). Kiểm tra lại vòng lặp vô tận hoặc độ phức tạp thuật toán.",
                    "execution_time_ms": self.timeout_seconds * 1000,
                    "memory_kb": 0.0,
                    "standard_tests_passed": 0,
                    "standard_tests_total": len(standard_tests),
                    "test_cases_passed_ratio": 0.0,
                    "custom_edge_tests_created": len(custom_edge_tests),
                    "edge_tests_passed": 0,
                    "edge_tests_total": len(custom_edge_tests),
                    "edge_tests_passed_ratio": 0.0,
                    "standard_results": [],
                    "edge_results": []
                }

            if proc.returncode != 0 and not os.path.exists(output_file):
                err_output = proc.stderr.strip() or proc.stdout.strip()
                return {
                    "success": False,
                    "error_type": "RuntimeError",
                    "message": f"Lỗi thực thi (Runtime Error):\n{err_output}",
                    "execution_time_ms": 0.0,
                    "memory_kb": 0.0,
                    "standard_tests_passed": 0,
                    "standard_tests_total": len(standard_tests),
                    "test_cases_passed_ratio": 0.0,
                    "custom_edge_tests_created": len(custom_edge_tests),
                    "edge_tests_passed": 0,
                    "edge_tests_total": len(custom_edge_tests),
                    "edge_tests_passed_ratio": 0.0,
                    "standard_results": [],
                    "edge_results": []
                }

            if os.path.exists(output_file):
                with open(output_file, "r", encoding="utf-8") as f:
                    res_data = json.load(f)
                    if res_data.get("function_error"):
                        res_data["success"] = False
                        res_data["message"] = res_data["function_error"]
                    return res_data

            return {
                "success": False,
                "error_type": "UnknownExecutionError",
                "message": "Không nhận được kết quả từ sandbox execution.",
                "execution_time_ms": 0.0,
                "memory_kb": 0.0,
                "standard_tests_passed": 0,
                "standard_tests_total": len(standard_tests),
                "test_cases_passed_ratio": 0.0,
                "custom_edge_tests_created": len(custom_edge_tests),
                "edge_tests_passed": 0,
                "edge_tests_total": len(custom_edge_tests),
                "edge_tests_passed_ratio": 0.0,
                "standard_results": [],
                "edge_results": []
            }
