# -*- coding: utf-8 -*-
"""
PROGRAMMING CODE SANDBOX
Thực thi và kiểm thử mã nguồn Python của sinh viên. Toàn bộ việc chạy mã được uỷ quyền cho
``packages.common.safe_sandbox.run_function_tests`` (tiến trình con cô lập, audit hook,
giá trị mong đợi không bao giờ đi vào tiến trình con, không ghi tệp vào thư mục làm việc).

Lớp này giữ nguyên API công khai cũ (``execute_and_test`` và dạng kết quả) cho ứng dụng và test.

Test biên (custom edge tests) của sinh viên:
* Đầu vào được chạy trên LỜI GIẢI MẪU trong sandbox để lấy giá trị mong đợi thật; đầu vào làm lời
  giải mẫu lỗi (vi phạm ràng buộc) bị coi là không hợp lệ.
* Kết quả mong đợi do sinh viên khai báo được đối chiếu với lời giải mẫu (``expected_verified``).
* Chỉ đếm các test biên HỢP LỆ và PHÂN BIỆT (khác nhau, không trùng test mẫu công khai, khai báo đúng).
* Giá trị của lời giải mẫu không được trả về trình duyệt.

NCS Nguyễn Trọng Nhân - Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử
"""

import ast
import json
from typing import Dict, Any, List, Optional

from packages.common import safe_sandbox
from .multi_lang_sandbox import run_compiled_tests, run_stdio_tests, static_check_compiled


class CodeSandboxSecurityError(Exception):
    pass


def canonical_json(value: Any) -> str:
    """Stable textual key for any JSON-like value (used for de-duplication)."""
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        return repr(value)


def _tc_input(tc: Dict[str, Any]) -> Any:
    if "input_args" in tc:
        return tc["input_args"]
    if "inputs" in tc:
        return tc["inputs"]
    return tc.get("input", [])


def _tc_expected(tc: Dict[str, Any]) -> Any:
    if "expected_output" in tc:
        return tc["expected_output"]
    return tc.get("expected")


_STATUS_TO_ERROR = {
    "SECURITY_VIOLATION": "SecurityViolation",
    "TIMEOUT": "TimeoutExpired",
    "RUNTIME_ERROR": "RuntimeError",
    "MEMORY_LIMIT": "MemoryLimitExceeded",
    "COMPILE_ERROR": "CompileError",
}


class ProgrammingCodeSandbox:
    """Facade over the shared hardened sandbox, keeping the legacy result shape."""

    def __init__(self, timeout_seconds: float = 3.0, python_path: Optional[str] = None):
        self.timeout_seconds = timeout_seconds
        # python_path kept for API compatibility; the shared sandbox always uses sys.executable -I -S.
        self.python_path = python_path

    # ------------------------------------------------------------------ static checks
    def analyze_ast_security(self, code_str: str) -> Optional[str]:
        """Friendly early messages (the shared sandbox audit hook is the real enforcement)."""
        try:
            tree = ast.parse(code_str or "")
        except SyntaxError as e:
            return f"Lỗi cú pháp (SyntaxError) tại dòng {e.lineno}: {e.msg}"
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "input":
                return ("Quy ước làm bài: Hệ thống chấm bài tự động qua lời gọi hàm (Function Calls). "
                        "Vui lòng không dùng lệnh input(), hãy dùng tham số hàm và trả về kết quả bằng lệnh return.")
        issues = safe_sandbox.static_check(code_str or "")
        if issues:
            return "Cảnh báo bảo mật sandbox: " + "; ".join(issues[:3])
        return None

    def _failure(self, error_type: str, message: str, standard_tests, edge_count: int,
                 execution_ms: float = 0.0) -> Dict[str, Any]:
        return {
            "success": False, "error_type": error_type, "message": message,
            "execution_time_ms": execution_ms, "memory_kb": 0.0,
            "standard_tests_passed": 0, "standard_tests_total": len(standard_tests),
            "hidden_tests_total": sum(1 for t in standard_tests if t.get("hidden")),
            "test_cases_passed_ratio": 0.0,
            "custom_edge_tests_created": 0, "custom_edge_tests_submitted": edge_count,
            "edge_tests_passed": 0, "edge_tests_total": 0, "edge_tests_passed_ratio": 0.0,
            "standard_results": [], "edge_results": [],
        }

    # ------------------------------------------------------------------ reference oracle
    def _reference_outputs(self, reference_solution: str, function_name: str,
                           inputs: List[Any], io_mode: str = "function") -> Optional[List[Dict[str, Any]]]:
        if not reference_solution or not inputs:
            return None
        cases = [{"input": inp, "hidden": False} for inp in inputs]
        if io_mode == "stdio":
            res = run_stdio_tests(reference_solution, "python", cases, timeout_s=self.timeout_seconds)
        else:
            res = safe_sandbox.run_function_tests(
                reference_solution, function_name, cases, timeout_s=self.timeout_seconds)
        if res.get("status") != "OK":
            return None
        return [{"ok": c["error"] is None, "output": c["actual"]} for c in res["cases"]]

    # ------------------------------------------------------------------ main entry point
    def execute_and_test(
        self,
        student_code: str,
        standard_tests: List[Dict[str, Any]],
        custom_edge_tests: Optional[List[Dict[str, Any]]] = None,
        function_name: Optional[str] = None,
        reference_solution: Optional[str] = None,
        language: str = "python",
        io_mode: str = "function",
    ) -> Dict[str, Any]:
        custom_edge_tests = list(custom_edge_tests or [])
        standard_tests = list(standard_tests or [])
        lang = (language or "python").lower()
        mode = (io_mode or "function").lower()

        if mode != "stdio":
            if lang == "python":
                sec_err = self.analyze_ast_security(student_code or "")
                if sec_err:
                    etype = "SyntaxError" if sec_err.startswith("Lỗi cú pháp") else "SecurityViolation"
                    return self._failure(etype, sec_err, standard_tests, len(custom_edge_tests))
            else:
                sec_err = static_check_compiled(student_code or "", lang)
                if sec_err:
                    return self._failure("SecurityViolation", sec_err, standard_tests, len(custom_edge_tests))

        # ---- validate the student's edge tests against the reference solution
        public_keys = {canonical_json(_tc_input(t)) for t in standard_tests if not t.get("hidden")}
        edge_inputs = [_tc_input(t) for t in custom_edge_tests]
        ref = self._reference_outputs(reference_solution or "", function_name or "", edge_inputs, io_mode=mode)
        seen = set()
        edge_meta = []
        for i, tc in enumerate(custom_edge_tests):
            key = canonical_json(edge_inputs[i])
            declared = _tc_expected(tc)
            meta = {"duplicate": key in seen, "same_as_public_test": key in public_keys,
                    "input_valid": True, "expected_verified": None, "oracle": declared}
            seen.add(key)
            if ref is not None:
                r = ref[i]
                meta["input_valid"] = r["ok"]
                if r["ok"]:
                    meta["oracle"] = r["output"]
                    if mode == "stdio":
                        meta["expected_verified"] = str(r["output"]).strip() == str(declared).strip()
                    else:
                        meta["expected_verified"] = safe_sandbox.outputs_equal(r["output"], declared)
                else:
                    meta["expected_verified"] = False
            meta["counted"] = (meta["input_valid"] and not meta["duplicate"] and not meta["same_as_public_test"]
                               and meta["expected_verified"] is not False)
            edge_meta.append(meta)

        # ---- run the student's code once on standard + edge inputs
        cases = []
        for i, t in enumerate(standard_tests):
            cases.append({"id": i + 1, "input": _tc_input(t), "expected": _tc_expected(t),
                          "hidden": bool(t.get("hidden"))})
        for i, t in enumerate(custom_edge_tests):
            c = {"id": f"edge_{i + 1}", "input": edge_inputs[i], "hidden": False}
            if edge_meta[i]["input_valid"]:
                c["expected"] = edge_meta[i]["oracle"]
            cases.append(c)

        if mode == "stdio":
            res = run_stdio_tests(student_code, lang, cases, timeout_s=max(self.timeout_seconds, 4.0))
        elif lang == "python":
            res = safe_sandbox.run_function_tests(student_code, function_name or "", cases,
                                                  timeout_s=self.timeout_seconds)
        else:
            res = run_compiled_tests(student_code, lang, function_name or "", cases,
                                     timeout_s=max(self.timeout_seconds, 4.0))
        status = res.get("status")
        if status != "OK":
            msg = res.get("message") or "Lỗi thực thi."
            if status == "SECURITY_VIOLATION":
                msg = "Cảnh báo bảo mật sandbox: " + msg
            elif status == "RUNTIME_ERROR":
                msg = "Lỗi thực thi (Runtime Error): " + msg
            return self._failure(_STATUS_TO_ERROR.get(status, "RuntimeError"), msg, standard_tests,
                                 len(custom_edge_tests), float(res.get("wall_ms") or 0.0)
                                 if status == "TIMEOUT" else 0.0)

        out_cases = res["cases"]
        n_std = len(standard_tests)
        std_results, edge_results = [], []
        std_pass = 0
        complexity_warning = None
        for i, c in enumerate(out_cases[:n_std]):
            hidden = c["hidden"]
            std_pass += int(bool(c["passed"]))
            err = c.get("error")
            is_complexity = bool(standard_tests[i].get("is_complexity_test", False))
            budget_ms = float(standard_tests[i].get("time_budget_ms") or 50.0)
            t_ms = float(c["time_ms"] or 0.0)
            if is_complexity and c["passed"] and t_ms > budget_ms and complexity_warning is None:
                complexity_warning = (
                    f"Cảnh báo độ phức tạp (D2.1/D5): Test hiệu năng quy mô lớn chạy mất {round(t_ms, 2)}ms "
                    f"(ngưỡng tối ưu {budget_ms}ms). Hãy tối ưu thuật toán (ví dụ giảm từ O(N²)/O(N) xuống O(N)/O(log N))."
                )
            std_results.append({
                "test_index": i + 1, "is_edge": False, "hidden": hidden,
                "is_complexity_test": is_complexity,
                "edge_description": "" if hidden else standard_tests[i].get("edge_description", ""),
                "input_args": c["input"], "expected_output": c["expected"], "actual_output": c["actual"],
                "passed": bool(c["passed"]), "execution_time_ms": c["time_ms"],
                "error_message": None if not err else (f"{err['type']}" if hidden else f"{err['type']}: {err['message']}"),
            })
        edge_pass = 0
        edge_total = 0
        for i, c in enumerate(out_cases[n_std:]):
            meta = edge_meta[i]
            passed = bool(c["passed"]) if meta["input_valid"] else False
            if meta["counted"]:
                edge_total += 1
                edge_pass += int(passed)
            err = c.get("error")
            edge_results.append({
                "test_index": i + 1, "is_edge": True,
                "edge_description": str(custom_edge_tests[i].get("edge_description", ""))[:200],
                "input_args": edge_inputs[i], "expected_output": _tc_expected(custom_edge_tests[i]),
                "actual_output": c["actual"], "passed": passed, "execution_time_ms": c["time_ms"],
                "error_message": None if not err else f"{err['type']}: {err['message']}",
                "input_valid": meta["input_valid"], "expected_verified": meta["expected_verified"],
                "duplicate": meta["duplicate"], "same_as_public_test": meta["same_as_public_test"],
                "counted": meta["counted"],
            })

        return {
            "success": True,
            "function_error": None,
            "execution_time_ms": res.get("execution_ms", 0.0),
            "wall_time_ms": res.get("wall_ms", 0.0),
            "memory_kb": 0.0,  # not measured by the shared sandbox
            "standard_tests_passed": std_pass,
            "standard_tests_total": n_std,
            "hidden_tests_total": sum(1 for t in standard_tests if t.get("hidden")),
            "test_cases_passed_ratio": round(std_pass / n_std, 4) if n_std else 1.0,
            "custom_edge_tests_created": edge_total,
            "custom_edge_tests_submitted": len(custom_edge_tests),
            "edge_tests_passed": edge_pass,
            "edge_tests_total": edge_total,
            "edge_tests_passed_ratio": round(edge_pass / edge_total, 4) if edge_total else 0.0,
            "edge_validated_by_reference": ref is not None,
            "complexity_warning": complexity_warning,
            "standard_results": std_results,
            "edge_results": edge_results,
            "stdout": (res.get("stdout") or "")[-2000:],
        }
