# -*- coding: utf-8 -*-
"""
MULTI-LANGUAGE SANDBOX (C++17 & Java)
Biên dịch và chạy mã nguồn C++ / Java của sinh viên trong thư mục tạm cô lập.
Giá trị mong đợi KHÔNG BAO GIỜ được đưa vào tiến trình con; chỉ trả về output thực tế để Python đối chiếu.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from packages.common import safe_sandbox

_CPP_FORBIDDEN = re.compile(
    r"(#\s*include\s*<\s*(fstream|filesystem|cstdio|cstdlib|unistd\.h|sys/|windows\.h|winsock)"
    r"|\b(system|popen|pclose|execv|execl|fork|fopen|freopen|remove|rename)\s*\()",
    re.I,
)
_JAVA_FORBIDDEN = re.compile(
    r"(\bjava\.(io\.File|nio\.file|net|lang\.reflect|lang\.Process)|"
    r"\b(Runtime\.getRuntime|ProcessBuilder|System\.exit|Files\.|Socket\b|ServerSocket\b))",
    re.I,
)


def static_check_compiled(code: str, language: str) -> Optional[str]:
    if not (code or "").strip():
        return "Mã nguồn không được để trống."
    if language == "cpp":
        m = _CPP_FORBIDDEN.search(code)
        if m:
            return f"Cảnh báo bảo mật sandbox C++: không được phép sử dụng '{m.group(0).strip()}'."
    elif language == "java":
        m = _JAVA_FORBIDDEN.search(code)
        if m:
            return f"Cảnh báo bảo mật sandbox Java: không được phép sử dụng '{m.group(0).strip()}'."
    return None


def _cpp_lit(val: Any) -> str:
    if isinstance(val, list):
        return "std::vector<int>{" + ", ".join(str(int(x)) for x in val) + "}"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(int(val))
    raise ValueError(f"Unsupported C++ arg type: {type(val).__name__}")


def _java_lit(val: Any) -> str:
    if isinstance(val, list):
        return "new int[]{" + ", ".join(str(int(x)) for x in val) + "}"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(int(val))
    raise ValueError(f"Unsupported Java arg type: {type(val).__name__}")


def _extract_args(inp: Any, function_name: str) -> List[Any]:
    if isinstance(inp, dict):
        if "nums" in inp and "target" in inp:
            return [inp["nums"], inp["target"]]
        return list(inp.values())
    if isinstance(inp, list):
        return inp
    return [inp]


def _run_cpp(code: str, function_name: str, cases: List[Dict[str, Any]], timeout_s: float) -> Dict[str, Any]:
    gpp = shutil.which("g++")
    if not gpp:
        return {"status": "COMPILE_ERROR", "message": "Trình biên dịch C++ (g++) chưa được cài đặt trên máy chủ."}

    ret_is_vec = function_name == "two_sum"
    call_name = "twoSum" if (function_name == "two_sum" and "twoSum" in code and "two_sum" not in code) else function_name

    case_blocks = []
    for idx, c in enumerate(cases):
        args = _extract_args(c["input"], function_name)
        arg_decls = []
        arg_names = []
        for ai, av in enumerate(args):
            if isinstance(av, list):
                arg_decls.append(f"std::vector<int> a{ai} = {_cpp_lit(av)};")
            else:
                arg_decls.append(f"int a{ai} = {_cpp_lit(av)};")
            arg_names.append(f"a{ai}")
        call_expr = f"sol.{call_name}({', '.join(arg_names)})"
        if ret_is_vec:
            print_res = 'std::cout << "["; for(size_t k=0;k<res.size();++k){if(k)std::cout<<","; std::cout<<res[k];} std::cout << "]";'
            res_decl = f"auto res = {call_expr};"
        else:
            print_res = "std::cout << res;"
            res_decl = f"auto res = {call_expr};"
        case_blocks.append(f"""
        {{
            {chr(10).join(arg_decls)}
            auto t0 = std::chrono::high_resolution_clock::now();
            {res_decl}
            auto t1 = std::chrono::high_resolution_clock::now();
            double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
            std::cout << "__CASE__|" << {idx} << "|" << ms << "|";
            {print_res}
            std::cout << "\\n";
        }}""")

    # Strip user main() if absent; wrap student Solution
    harness = f"""#include <iostream>
#include <vector>
#include <unordered_map>
#include <map>
#include <algorithm>
#include <chrono>
#include <string>
using namespace std;

{code}

int main() {{
    Solution sol;
    {"".join(case_blocks)}
    return 0;
}}
"""
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "main.cpp"
        exe = Path(td) / "main.out"
        src.write_text(harness, encoding="utf-8")
        comp = subprocess.run([gpp, "-std=c++17", "-O2", str(src), "-o", str(exe)],
                              capture_output=True, text=True, timeout=15)
        if comp.returncode != 0:
            err_msg = (comp.stderr or comp.stdout or "Lỗi biên dịch C++").strip()[:1200]
            return {"status": "COMPILE_ERROR", "message": err_msg}
        t0 = time.perf_counter()
        try:
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return {"status": "TIMEOUT", "message": f"Vượt quá giới hạn thời gian {timeout_s}s.", "wall_ms": timeout_s * 1000}
        wall_ms = round((time.perf_counter() - t0) * 1000, 2)
        if run.returncode != 0:
            return {"status": "RUNTIME_ERROR", "message": (run.stderr or "Runtime Error").strip()[:800]}
        return _parse_case_lines(run.stdout, cases, wall_ms)


def _run_java(code: str, function_name: str, cases: List[Dict[str, Any]], timeout_s: float) -> Dict[str, Any]:
    javac = shutil.which("javac")
    java = shutil.which("java")
    if not javac or not java:
        return {"status": "COMPILE_ERROR", "message": "Trình biên dịch Java (JDK) chưa được cài đặt trên máy chủ."}

    ret_is_arr = function_name == "two_sum"
    call_name = "twoSum" if (function_name == "two_sum" and "twoSum" in code and "two_sum" not in code) else function_name
    cleaned_code = re.sub(r"\bpublic\s+class\s+Solution\b", "class Solution", code)

    case_blocks = []
    for idx, c in enumerate(cases):
        args = _extract_args(c["input"], function_name)
        arg_exprs = [_java_lit(av) for av in args]
        call_expr = f"sol.{call_name}({', '.join(arg_exprs)})"
        if ret_is_arr:
            out_expr = "java.util.Arrays.toString(res).replace(\" \", \"\")"
            res_decl = f"int[] res = {call_expr};"
        else:
            out_expr = "String.valueOf(res)"
            res_decl = f"int res = {call_expr};"
        case_blocks.append(f"""
        {{
            long t0 = System.nanoTime();
            {res_decl}
            double ms = (System.nanoTime() - t0) / 1e6;
            System.out.println("__CASE__|" + {idx} + "|" + ms + "|" + ({out_expr}));
        }}""")

    main_src = f"""import java.util.*;

{cleaned_code}

public class Main {{
    public static void main(String[] args) {{
        Solution sol = new Solution();
        {"".join(case_blocks)}
    }}
}}
"""
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "Main.java"
        src.write_text(main_src, encoding="utf-8")
        comp = subprocess.run([javac, "-encoding", "UTF-8", str(src)], capture_output=True, text=True, timeout=20)
        if comp.returncode != 0:
            err_msg = (comp.stderr or comp.stdout or "Lỗi biên dịch Java").strip()[:1200]
            return {"status": "COMPILE_ERROR", "message": err_msg}
        t0 = time.perf_counter()
        try:
            run = subprocess.run([java, "-Xmx256m", "-cp", td, "Main"],
                                 capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return {"status": "TIMEOUT", "message": f"Vượt quá giới hạn thời gian {timeout_s}s.", "wall_ms": timeout_s * 1000}
        wall_ms = round((time.perf_counter() - t0) * 1000, 2)
        if run.returncode != 0:
            return {"status": "RUNTIME_ERROR", "message": (run.stderr or "Runtime Error").strip()[:800]}
        return _parse_case_lines(run.stdout, cases, wall_ms)


def _parse_case_lines(stdout: str, cases: List[Dict[str, Any]], wall_ms: float) -> Dict[str, Any]:
    parsed: Dict[int, Dict[str, Any]] = {}
    user_stdout: List[str] = []
    for line in (stdout or "").splitlines():
        if line.startswith("__CASE__|"):
            parts = line.split("|", 3)
            if len(parts) == 4:
                idx = int(parts[1])
                ms = round(float(parts[2]), 3)
                try:
                    val = json.loads(parts[3])
                except Exception:
                    val = parts[3].strip()
                parsed[idx] = {"actual": val, "time_ms": ms}
        else:
            user_stdout.append(line)

    out_cases = []
    total_ms = 0.0
    for i, c in enumerate(cases):
        got = parsed.get(i)
        if got is None:
            out_cases.append({
                "id": c.get("id"), "input": c.get("input"), "expected": c.get("expected"),
                "actual": None, "passed": False, "time_ms": 0.0,
                "hidden": bool(c.get("hidden")), "error": {"type": "RuntimeError", "message": "Không có kết quả"},
            })
        else:
            total_ms += got["time_ms"]
            passed = safe_sandbox.outputs_equal(got["actual"], c.get("expected")) if "expected" in c else False
            out_cases.append({
                "id": c.get("id"), "input": c.get("input"), "expected": c.get("expected"),
                "actual": got["actual"], "passed": passed, "time_ms": got["time_ms"],
                "hidden": bool(c.get("hidden")), "error": None,
            })

    return {
        "status": "OK",
        "cases": out_cases,
        "execution_ms": round(total_ms, 2),
        "wall_ms": wall_ms,
        "stdout": "\n".join(user_stdout)[-2000:],
    }


def run_compiled_tests(
    code: str,
    language: str,
    function_name: str,
    cases: List[Dict[str, Any]],
    timeout_s: float = 4.0,
) -> Dict[str, Any]:
    err = static_check_compiled(code, language)
    if err:
        return {"status": "SECURITY_VIOLATION", "message": err}
    if language == "cpp":
        return _run_cpp(code, function_name, cases, timeout_s)
    if language == "java":
        return _run_java(code, function_name, cases, timeout_s)
    return {"status": "COMPILE_ERROR", "message": f"Ngôn ngữ chưa hỗ trợ: {language}"}
