"""Hardened Python sandbox shared by the research platforms.

Design (defence in depth):
1. Expected outputs never enter the child process. The child only receives the
   student code and the test inputs, calls the function and returns JSON values.
   The parent process compares them, so the student cannot forge "passed".
2. The child runs ``python -I -S`` (isolated mode, no site-packages) in an empty
   temporary directory with a minimal environment (no secrets inherited).
3. Before student code runs, the child installs a ``sys.addaudithook`` that
   blocks process creation, file access, sockets, ctypes, frame/gc
   introspection and imports outside an allow-list. Audit hooks cannot be
   removed from Python code.
4. On POSIX the child gets rlimits (CPU, address space, files, processes).
5. Wall-clock timeout and output size cap in the parent.

This is far stronger than an AST blacklist, but it is still an in-host
sandbox. For high-stakes production use, run the platform inside a container
as an unprivileged user without network (see Dockerfile) or use Judge0.
"""
from __future__ import annotations

import ast
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Sequence

DEFAULT_TIMEOUT_S = float(os.getenv("SANDBOX_TIMEOUT_S", "4"))
DEFAULT_MEMORY_MB = int(os.getenv("SANDBOX_MEMORY_MB", "256"))
MAX_OUTPUT_BYTES = 256 * 1024
MAX_CODE_CHARS = 20000

# Modules student code may import.
STUDENT_ALLOWED_MODULES = frozenset({
    "math", "cmath", "collections", "itertools", "functools", "heapq", "bisect",
    "re", "string", "random", "statistics", "decimal", "fractions", "typing",
    "dataclasses", "copy", "json", "operator", "array", "enum", "datetime", "sys",
})

# Friendly, early rejection (the audit hook is the real enforcement).
_FORBIDDEN_NAMES = frozenset({
    "eval", "exec", "compile", "open", "input", "__import__", "breakpoint",
    "globals", "locals", "vars", "getattr", "setattr", "delattr", "memoryview",
})
_FORBIDDEN_ATTR_PREFIX = "__"
_ALLOWED_DUNDERS = frozenset({"__init__", "__name__", "__repr__", "__str__", "__eq__",
                              "__lt__", "__le__", "__gt__", "__ge__", "__hash__",
                              "__len__", "__iter__", "__next__", "__contains__",
                              "__getitem__", "__setitem__", "__main__", "__doc__"})

_CHILD_HARNESS = r'''
import sys, json, time, copy, io, os
import math, cmath, collections, collections.abc, itertools, functools, heapq, bisect
import re, string, random, statistics, decimal, fractions, typing, dataclasses
import operator, array, enum, datetime


def _main():
    real_out = sys.__stdout__
    hard_exit = os._exit
    # -I ignores PYTHONIOENCODING, so decode/encode explicitly.
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    allowed = frozenset(payload["allowed"])
    block_prefix = ("os.", "subprocess.", "socket.", "ctypes.", "winreg.", "_winapi.",
                    "msvcrt.", "shutil.", "glob.", "pty.", "fcntl.", "resource.",
                    "_posixsubprocess.", "signal.", "mmap.", "urllib.", "http.",
                    "ftplib.", "smtplib.", "poplib.", "imaplib.", "nntplib.", "telnetlib.",
                    "webbrowser.", "pickle.", "marshal.", "shelve.", "sqlite3.", "cpython.")
    block_exact = frozenset({"open", "builtins.input", "builtins.input/result",
                             "sys._getframe", "sys._current_frames", "sys.settrace",
                             "sys.setprofile", "sys._getframemodulename",
                             "gc.get_objects", "gc.get_referrers", "gc.get_referents",
                             "_thread.start_new_thread", "code.__new__", "function.__new__",
                             "object.__getattr__", "sys.addaudithook"})
    blocked_internal = frozenset({"_posixsubprocess", "_winapi", "_ctypes", "_socket",
                                  "_ssl", "_multiprocessing", "_signal", "_thread",
                                  "posix", "nt", "_io", "_pickle", "_sqlite3", "mmap", "_imp"})

    def to_jsonable(v, depth=0):
        if depth > 20:
            raise ValueError("Cấu trúc dữ liệu trả về quá sâu.")
        if v is None or isinstance(v, (bool, int, str)):
            return v
        if isinstance(v, float):
            if v != v or v in (float("inf"), float("-inf")):
                return repr(v)
            return v
        if isinstance(v, (list, tuple)):
            return [to_jsonable(x, depth + 1) for x in v]
        if isinstance(v, (set, frozenset)):
            items = [to_jsonable(x, depth + 1) for x in v]
            try:
                return sorted(items)
            except TypeError:
                return items
        if isinstance(v, dict):
            return {str(k): to_jsonable(x, depth + 1) for k, x in v.items()}
        raise TypeError("Kiểu trả về '%s' không được hỗ trợ (chỉ số, chuỗi, list, dict, set, bool, None)." % type(v).__name__)

    def deepest_line(exc):
        # tb_frame is blocked by the audit hook; tb_lineno/tb_next are not.
        tb = exc.__traceback__
        line = None
        depth = 0
        while tb is not None:
            if depth >= 1:  # depth 0 is the harness call site
                line = tb.tb_lineno
            tb = tb.tb_next
            depth += 1
        return line

    buf = io.StringIO()
    result = {"compile_error": None, "results": []}
    g = {"__name__": "__student__", "__builtins__": __builtins__}
    try:
        code = compile(payload["code"], "<student>", "exec")
    except SyntaxError as e:
        result["compile_error"] = {"type": "SyntaxError", "message": str(e.msg)[:500], "line": e.lineno}
        code = None

    def hook(event, args):
        if event == "import":
            name = str(args[0] or "")
            top = name.split(".")[0]
            if top in blocked_internal:
                raise ImportError("Thư viện '%s' không được phép trong môi trường chấm bài." % name)
            if top in allowed or top.startswith("_") or top == "encodings":
                return
            raise ImportError("Thư viện '%s' không được phép trong môi trường chấm bài." % name)
        if event in block_exact or event.startswith(block_prefix):
            raise PermissionError("Thao tác '%s' bị chặn trong sandbox." % event)

    # From here on the hook is permanent: Python code cannot remove or disarm it.
    sys.stdout = buf
    sys.stderr = buf
    sys.addaudithook(hook)

    if code is not None:
        try:
            exec(code, g)
        except BaseException as e:
            result["compile_error"] = {"type": type(e).__name__, "message": str(e)[:500], "line": deepest_line(e)}

    if result["compile_error"] is None:
        fn = g.get(payload.get("function_name") or "")
        if not callable(fn):
            result["compile_error"] = {"type": "NameError", "message": "Không tìm thấy hàm '%s'." % payload.get("function_name"), "line": None}
        else:
            for args in payload["inputs"]:
                t0 = time.perf_counter()
                item = {"ok": True, "output": None, "error": None}
                try:
                    call_args = copy.deepcopy(args)
                    if isinstance(call_args, dict):
                        out = fn(**call_args)
                    elif isinstance(call_args, list):
                        out = fn(*call_args)
                    else:
                        out = fn(call_args)
                    item["output"] = to_jsonable(out)
                except BaseException as e:
                    item["ok"] = False
                    item["error"] = {"type": type(e).__name__, "message": str(e)[:500], "line": deepest_line(e)}
                item["time_ms"] = round((time.perf_counter() - t0) * 1000, 3)
                result["results"].append(item)

    result["stdout"] = buf.getvalue()[-4000:]
    real_out.write("\n__SANDBOX_RESULT__" + json.dumps(result, ensure_ascii=True))
    real_out.flush()
    hard_exit(0)


_main()
'''


def static_check(code: str) -> List[str]:
    """Return a list of human readable violations (empty if OK)."""
    issues: List[str] = []
    if len(code) > MAX_CODE_CHARS:
        return [f"Mã nguồn quá dài (>{MAX_CODE_CHARS} ký tự)."]
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"Lỗi cú pháp dòng {e.lineno}: {e.msg}"]
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for n in names:
                if n.split(".")[0] not in STUDENT_ALLOWED_MODULES:
                    issues.append(f"Dòng {node.lineno}: không được import '{n}'.")
        elif isinstance(node, ast.Name) and node.id in _FORBIDDEN_NAMES:
            issues.append(f"Dòng {node.lineno}: không được dùng '{node.id}'.")
        elif isinstance(node, ast.Attribute) and node.attr.startswith(_FORBIDDEN_ATTR_PREFIX) \
                and node.attr not in _ALLOWED_DUNDERS:
            issues.append(f"Dòng {node.lineno}: không được truy cập thuộc tính '{node.attr}'.")
    return issues


def _posix_limits(timeout_s: float, memory_mb: int):
    def _apply():  # pragma: no cover - POSIX only
        import resource
        cpu = max(1, int(math.ceil(timeout_s)) + 1)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
        mem = memory_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
        except (ValueError, OSError):
            pass
        os.setsid()
    return _apply


def _run_child(payload: Dict[str, Any], timeout_s: float, memory_mb: int) -> Dict[str, Any]:
    env = {"PYTHONIOENCODING": "utf-8", "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"}
    if os.name == "nt":
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", r"C:\Windows")
    with tempfile.TemporaryDirectory(prefix="sbx_") as workdir:
        kwargs: Dict[str, Any] = dict(input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                                      capture_output=True, timeout=timeout_s, cwd=workdir, env=env)
        if os.name != "nt":
            kwargs["preexec_fn"] = _posix_limits(timeout_s, memory_mb)
        else:
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        t0 = time.perf_counter()
        try:
            proc = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", _CHILD_HARNESS], **kwargs)
        except subprocess.TimeoutExpired:
            return {"status": "TIMEOUT", "wall_ms": round(timeout_s * 1000), "message":
                    f"Vượt quá thời gian cho phép ({timeout_s:.1f}s). Kiểm tra vòng lặp vô hạn hoặc độ phức tạp."}
        wall_ms = round((time.perf_counter() - t0) * 1000, 2)
    out = proc.stdout[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")
    marker = "\n__SANDBOX_RESULT__"
    idx = out.rfind(marker)
    if idx < 0:
        err = proc.stderr[-2000:].decode("utf-8", errors="replace")
        status = "MEMORY_LIMIT" if "MemoryError" in err else "RUNTIME_ERROR"
        return {"status": status, "wall_ms": wall_ms,
                "message": "Chương trình kết thúc bất thường." + (f" {err.strip()[-300:]}" if err else "")}
    try:
        data = json.loads(out[idx + len(marker):])
    except json.JSONDecodeError:
        return {"status": "RUNTIME_ERROR", "wall_ms": wall_ms, "message": "Không đọc được kết quả từ sandbox."}
    data["status"] = "OK"
    data["wall_ms"] = wall_ms
    return data


def outputs_equal(expected: Any, actual: Any, float_tol: float = 1e-6) -> bool:
    """Structural comparison done in the parent process on plain JSON values."""
    if isinstance(expected, bool) or isinstance(actual, bool):
        return type(expected) is type(actual) and expected == actual
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return math.isclose(float(expected), float(actual), rel_tol=float_tol, abs_tol=float_tol)
    if isinstance(expected, tuple):
        expected = list(expected)
    if isinstance(expected, list) and isinstance(actual, list):
        return len(expected) == len(actual) and all(outputs_equal(e, a, float_tol) for e, a in zip(expected, actual))
    if isinstance(expected, dict) and isinstance(actual, dict):
        return set(map(str, expected)) == set(actual) and all(
            outputs_equal(v, actual[str(k)], float_tol) for k, v in expected.items())
    return expected == actual


def run_function_tests(code: str, function_name: str, test_cases: Sequence[Dict[str, Any]],
                       timeout_s: Optional[float] = None, memory_mb: Optional[int] = None) -> Dict[str, Any]:
    """Run ``function_name`` from ``code`` on each test case.

    ``test_cases`` items: ``{"input": <list args | dict kwargs | single value>,
    "expected": <json value or omitted>, "hidden": bool, "id": optional}``.
    Expected values stay in this (parent) process.
    """
    timeout_s = timeout_s or DEFAULT_TIMEOUT_S
    memory_mb = memory_mb or DEFAULT_MEMORY_MB
    issues = static_check(code)
    if issues:
        return {"status": "SECURITY_VIOLATION", "issues": issues, "passed": 0, "total": len(test_cases),
                "pass_ratio": 0.0, "cases": [], "message": issues[0]}
    payload = {"code": code, "function_name": function_name,
               "inputs": [tc.get("input") for tc in test_cases], "allowed": sorted(STUDENT_ALLOWED_MODULES)}
    raw = _run_child(payload, timeout_s, memory_mb)
    total = len(test_cases)
    if raw["status"] != "OK":
        return {**raw, "passed": 0, "total": total, "pass_ratio": 0.0, "cases": []}
    if raw.get("compile_error"):
        ce = raw["compile_error"]
        return {"status": "COMPILE_ERROR", "passed": 0, "total": total, "pass_ratio": 0.0, "cases": [],
                "wall_ms": raw["wall_ms"], "stdout": raw.get("stdout", ""),
                "message": f"{ce['type']}: {ce['message']}" + (f" (dòng {ce['line']})" if ce.get("line") else "")}
    cases = []
    passed = 0
    for i, (tc, res) in enumerate(zip(test_cases, raw["results"])):
        has_expected = "expected" in tc
        ok = bool(res["ok"]) and (outputs_equal(tc["expected"], res["output"]) if has_expected else True)
        passed += int(ok and has_expected)
        hidden = bool(tc.get("hidden"))
        cases.append({
            "id": tc.get("id", i + 1), "hidden": hidden, "passed": ok if has_expected else None,
            "input": None if hidden else tc.get("input"),
            "expected": None if hidden or not has_expected else tc["expected"],
            "actual": None if hidden else res["output"],
            "error": res["error"], "time_ms": res["time_ms"],
        })
    graded = sum(1 for tc in test_cases if "expected" in tc)
    exec_ms = round(sum(c["time_ms"] for c in cases), 3)
    return {"status": "OK", "passed": passed, "total": graded, "pass_ratio": round(passed / graded, 4) if graded else 0.0,
            "all_passed": graded > 0 and passed == graded, "cases": cases, "execution_ms": exec_ms,
            "wall_ms": raw["wall_ms"], "stdout": raw.get("stdout", "")}
