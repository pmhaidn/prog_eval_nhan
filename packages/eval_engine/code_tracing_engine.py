# -*- coding: utf-8 -*-
"""
CODE TRACING & MENTAL EXECUTION CHALLENGE ENGINE
Kích hoạt khi RULE_AI_DEPENDENCY_WARNING (độ tương đồng với phản hồi AI cao & tỷ lệ tự gõ thấp)
hoặc khi sinh viên tự luyện tập.
Tenant: prog_eval_agent | NCS Nguyễn Trọng Nhân

Thiết kế (Phase 1):
* Mỗi thử thách là một BẢN THỂ (instance) lưu ở máy chủ: câu hỏi kèm đáp án chỉ nằm trong CSDL,
  trình duyệt chỉ nhận ``id`` + ``prompt``. ``challenge_id`` không tồn tại -> 404 (không tự đạt).
* Câu hỏi gồm: (1) bộ câu hỏi truy vết soạn sẵn cho từng bài toán (khoá theo task_id đã seed),
  (2) câu "dự đoán đầu ra" sinh tự động: chạy CHÍNH HÀM SINH VIÊN đã nộp trong sandbox với một
  đầu vào nhỏ ngẫu nhiên; sinh viên phải dự đoán kết quả.
* So khớp đáp án: chuẩn hoá rồi so sánh BẰNG NHAU (không dùng ``expected in answer``).
* Mỗi bản thể chỉ được trả lời một lần; trả lời sai không lộ đáp án.
"""

import ast
import json
import random
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from packages.common import safe_sandbox

ERROR_ANSWER = "lỗi"

PREDEFINED_CHALLENGES: Dict[str, List[Dict[str, Any]]] = {
    "TASK_ALGO_BINARY_SEARCH_ROTATED": [
        {
            "template_id": "TRACE_ROTATED_BS_01",
            "title": "Truy vết Biến Vòng lặp Tìm kiếm Nhị phân Mảng Xoay vòng",
            "problem_context": "Cho mảng nums = [4, 5, 6, 7, 0, 1, 2] và target = 0 (thuật toán tìm kiếm nhị phân cải tiến).",
            "description": ("Hãy chạy mô phỏng trong đầu (Mental Execution) và xác định trạng thái các biến "
                            "ở lần lặp đầu tiên của thuật toán Binary Search trên mảng xoay vòng."),
            "questions": [
                {"id": "q1_mid", "prompt": "Tại lần lặp 1 (left = 0, right = 6), giá trị chỉ số 'mid' bằng bao nhiêu?",
                 "accepted": ["3"], "explanation": "mid = (0 + 6) // 2 = 3."},
                {"id": "q2_num_mid", "prompt": "Giá trị phần tử nums[mid] là bao nhiêu?",
                 "accepted": ["7"], "explanation": "nums[3] = 7."},
                {"id": "q3_branch", "prompt": "Điều kiện nums[left] <= nums[mid] (tức 4 <= 7) là True hay False?",
                 "accepted": ["true", "đúng"], "explanation": "4 <= 7 nên nửa trái [4, 5, 6, 7] đã sắp xếp tăng dần."},
                {"id": "q4_next_left", "prompt": "Vì target = 0 không nằm trong [4, 7), giá trị mới của 'left' ở bước tiếp theo là bao nhiêu?",
                 "accepted": ["4"], "explanation": "Rẽ nhánh else: left = mid + 1 = 4."},
            ],
        },
        {
            "template_id": "TRACE_ROTATED_BS_02",
            "title": "Mental Execution: Phần tử không tồn tại trong mảng xoay vòng",
            "problem_context": "Cho mảng nums = [4, 5, 6, 7, 0, 1, 2] và target = 3 (thuật toán tìm kiếm nhị phân cải tiến).",
            "description": "Dự đoán các bước chính khi target không có trong mảng.",
            "questions": [
                {"id": "q1_mid", "prompt": "Ở lần lặp đầu tiên (left = 0, right = 6), nums[mid] bằng bao nhiêu?",
                 "accepted": ["7"], "explanation": "mid = 3, nums[3] = 7."},
                {"id": "q2_side", "prompt": "Vì 3 không thuộc [4, 7), con trỏ nào thay đổi? (left hoặc right)",
                 "accepted": ["left"], "explanation": "left = mid + 1 = 4."},
                {"id": "q3_result", "prompt": "Giá trị hàm trả về ở lệnh return cuối cùng là gì?",
                 "accepted": ["-1"], "explanation": "Vòng lặp kết thúc khi left > right, hàm trả về -1."},
            ],
        },
    ],
    "TASK_ARRAY_TWO_SUM": [
        {
            "template_id": "TRACE_TWO_SUM_HASHMAP_01",
            "title": "Truy vết Kỹ thuật Bảng băm (Hash Map) cho Two Sum",
            "problem_context": ("Cho nums = [2, 7, 11, 15], target = 9 và thuật toán: duyệt i, num; diff = target - num; "
                                "nếu diff có trong từ điển seen thì trả về [seen[diff], i]; ngược lại seen[num] = i."),
            "description": "Hãy chạy mô phỏng trong đầu từng vòng lặp của thuật toán Hash Map O(N).",
            "questions": [
                {"id": "q1_diff0", "prompt": "Ở vòng lặp đầu tiên (i = 0, num = 2), diff bằng bao nhiêu?",
                 "accepted": ["7"], "explanation": "diff = 9 - 2 = 7."},
                {"id": "q2_diff1", "prompt": "Ở vòng lặp thứ hai (i = 1, num = 7), diff bằng bao nhiêu?",
                 "accepted": ["2"], "explanation": "diff = 9 - 7 = 2."},
                {"id": "q3_in_seen", "prompt": "Tại vòng lặp thứ hai, biểu thức `diff in seen` là True hay False?",
                 "accepted": ["true", "đúng"], "explanation": "seen = {2: 0} sau vòng 1, nên 2 in seen là True."},
                {"id": "q4_return", "prompt": "Hàm trả về giá trị gì?",
                 "accepted": ["[0,1]"], "explanation": "Trả về [seen[2], 1] = [0, 1]."},
            ],
        },
    ],
    "TASK_DP_CLIMB_STAIRS": [
        {
            "title": "Truy vết Quy hoạch động – Leo cầu thang",
            "problem_context": "Cho n = 5, sử dụng công thức f(i) = f(i-1) + f(i-2) với f(1) = 1, f(2) = 2.",
            "description": "Hãy truy vết giá trị các bước quy hoạch động.",
            "questions": [
                {"id": "q1_f3", "prompt": "Giá trị f(3) bằng bao nhiêu?", "accepted": ["3"],
                 "explanation": "f(3) = f(2) + f(1) = 2 + 1 = 3."},
                {"id": "q2_f4", "prompt": "Giá trị f(4) bằng bao nhiêu?", "accepted": ["5"],
                 "explanation": "f(4) = f(3) + f(2) = 3 + 2 = 5."},
                {"id": "q3_f5", "prompt": "Kết quả climb_stairs(5) trả về bao nhiêu?", "accepted": ["8"],
                 "explanation": "f(5) = f(4) + f(3) = 5 + 3 = 8."},
            ],
        },
    ],
    "TASK_DP_MAX_SUBARRAY": [
        {
            "title": "Truy vết thuật toán Kadane",
            "problem_context": "Cho nums = [-2, 1, -3, 4, -1, 2], khởi tạo cur = best = -2.",
            "description": "Theo dõi biến cur = max(x, cur + x) và best qua từng phần tử.",
            "questions": [
                {"id": "q1_idx1", "prompt": "Tại phần tử x = 1 (chỉ số 1), cur cập nhật thành bao nhiêu?", "accepted": ["1"],
                 "explanation": "max(1, -2 + 1) = 1."},
                {"id": "q2_idx3", "prompt": "Tại phần tử x = 4 (chỉ số 3, sau khi qua -3), cur bằng bao nhiêu?", "accepted": ["4"],
                 "explanation": "Trước đó cur = -2, max(4, -2 + 4) = 4."},
                {"id": "q3_best", "prompt": "Kết quả best sau khi duyệt hết mảng [-2, 1, -3, 4, -1, 2] là bao nhiêu?", "accepted": ["5"],
                 "explanation": "Đoạn 4, -1, 2 cho tổng 5."},
            ],
        },
    ],
    "TASK_DP_HOUSE_ROBBER": [
        {
            "title": "Truy vết Quy hoạch động – Chọn dãy không kề",
            "problem_context": "Cho nums = [2, 7, 9, 3], prev2 = 0, prev1 = 0; mỗi bước: prev2, prev1 = prev1, max(prev1, prev2 + x).",
            "description": "Truy vết giá trị tối ưu tại từng bước.",
            "questions": [
                {"id": "q1_step2", "prompt": "Sau 2 phần tử đầu [2, 7], giá trị prev1 bằng bao nhiêu?", "accepted": ["7"],
                 "explanation": "max(2, 0+7) = 7."},
                {"id": "q2_step3", "prompt": "Tại x = 9 (chỉ số 2), prev1 cập nhật thành bao nhiêu?", "accepted": ["11"],
                 "explanation": "max(7, 2 + 9) = 11."},
                {"id": "q3_final", "prompt": "Kết quả house_robber([2, 7, 9, 3]) bằng bao nhiêu?", "accepted": ["11"],
                 "explanation": "max(11, 7 + 3) = 11."},
            ],
        },
    ],
    "TASK_ARRAY_SUBARRAY_SUM_K": [
        {
            "title": "Truy vết Prefix Sum + Hash Map",
            "problem_context": "Cho nums = [1, 2, 3], k = 3, cnt = {0: 1}, cur = 0, ans = 0.",
            "description": "Truy vết tổng tiền tố cur và số đoạn con tìm được.",
            "questions": [
                {"id": "q1_cur2", "prompt": "Sau phần tử x = 2 (chỉ số 1), giá trị cur bằng bao nhiêu?", "accepted": ["3"],
                 "explanation": "cur = 1 + 2 = 3."},
                {"id": "q2_lookup", "prompt": "Khi cur = 3, k = 3, ta tra cứu khóa nào trong cnt? (cur - k)", "accepted": ["0"],
                 "explanation": "cur - k = 3 - 3 = 0, cnt[0] = 1 nên ans tăng 1."},
                {"id": "q3_ans", "prompt": "Kết quả cuối cùng ans cho nums = [1, 2, 3], k = 3 là bao nhiêu?", "accepted": ["2"],
                 "explanation": "Có 2 đoạn [1, 2] và [3]."},
            ],
        },
    ],
    "TASK_CP_ARRAY_SUM_STDIO": [
        {
            "title": "Truy vết đọc STDIN – Tổng dãy số",
            "problem_context": "Input STDIN:\n3\n-2 5 7",
            "description": "Kiểm tra cách tách token và tính tổng.",
            "questions": [
                {"id": "q1_n", "prompt": "Số lượng phần tử N đọc từ dòng đầu là bao nhiêu?", "accepted": ["3"],
                 "explanation": "Token đầu tiên là 3."},
                {"id": "q2_out", "prompt": "Chương trình in ra STDOUT kết quả nào?", "accepted": ["10"],
                 "explanation": "-2 + 5 + 7 = 10."},
            ],
        },
    ],
}


# ----------------------------------------------------------------- normalisation
def _canon_value(v: Any) -> str:
    return json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def normalize_answer(raw: Any) -> str:
    """Canonical text: lower-case, no whitespace; Python/JSON literals rendered as canonical JSON."""
    s = str(raw if raw is not None else "").strip()
    if not s:
        return ""
    low = s.lower()
    if low in {"true", "đúng", "dung"}:
        return "true"
    if low in {"false", "sai"}:
        return "false"
    if low in {"none", "null"}:
        return "null"
    if low in {"lỗi", "loi", "error", "exception"}:
        return ERROR_ANSWER
    for parser in (json.loads, ast.literal_eval):
        try:
            v = parser(s)
            if isinstance(v, tuple):
                v = list(v)
            if isinstance(v, (int, float, list, dict, bool)) or v is None:
                return _canon_value(v)
        except Exception:
            continue
    return re.sub(r"\s+", "", low)


def expected_from_output(value: Any) -> List[str]:
    """Accepted normalised answers for a sandbox output value."""
    acc = [_canon_value(value)]
    if isinstance(value, str):
        acc.append(re.sub(r"\s+", "", value.strip().lower()))
    if isinstance(value, bool):
        acc.append("true" if value else "false")
    return list(dict.fromkeys(acc))


# ----------------------------------------------------------------- random small inputs
def _gen_rotated_search(rng: random.Random) -> Dict[str, Any]:
    n = rng.randint(3, 6)
    base = sorted(rng.sample(range(-9, 20), n))
    k = rng.randrange(n)
    nums = base[k:] + base[:k]
    target = rng.choice(nums) if rng.random() < 0.7 else rng.choice([x for x in range(-9, 20) if x not in nums])
    return {"nums": nums, "target": target}


def _gen_two_sum(rng: random.Random) -> Dict[str, Any]:
    n = rng.randint(3, 5)
    nums = rng.sample(range(-9, 20), n)
    i, j = sorted(rng.sample(range(n), 2))
    return {"nums": nums, "target": nums[i] + nums[j]}


INPUT_GENERATORS: Dict[str, Callable[[random.Random], Any]] = {
    "TASK_ALGO_BINARY_SEARCH_ROTATED": _gen_rotated_search,
    "TASK_ARRAY_TWO_SUM": _gen_two_sum,
}


def format_call(function_name: str, inp: Any) -> str:
    if isinstance(inp, dict):
        args = ", ".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in inp.items())
    elif isinstance(inp, list):
        args = ", ".join(json.dumps(v, ensure_ascii=False) for v in inp)
    else:
        args = json.dumps(inp, ensure_ascii=False)
    return f"{function_name}({args})"


class CodeTracingEngine:
    """Sinh và thẩm định bài tập Code Tracing / Mental Execution (đáp án chỉ ở máy chủ)."""

    PREDEFINED_CHALLENGES = PREDEFINED_CHALLENGES

    @classmethod
    def predict_output_question(cls, task_id: str, function_name: str, student_code: str,
                                public_inputs: List[Any], rng: Optional[random.Random] = None,
                                timeout_s: float = 3.0) -> Optional[Dict[str, Any]]:
        """Run the STUDENT's own function on a random small input; return a question with server-side answer."""
        if not student_code or not function_name:
            return None
        rng = rng or random.SystemRandom()
        gen = INPUT_GENERATORS.get(task_id)
        if gen is not None:
            inp = gen(rng)
        elif public_inputs:
            inp = rng.choice(public_inputs)
        else:
            return None
        res = safe_sandbox.run_function_tests(student_code, function_name, [{"input": inp}], timeout_s=timeout_s)
        if res.get("status") != "OK" or not res.get("cases"):
            return None
        case = res["cases"][0]
        if case.get("error"):
            accepted = [ERROR_ANSWER]
            explanation = f"Hàm của bạn phát sinh lỗi {case['error']['type']} với đầu vào này."
        else:
            accepted = expected_from_output(case["actual"])
            explanation = f"Hàm của bạn trả về {json.dumps(case['actual'], ensure_ascii=False)}."
        call = format_call(function_name, inp)
        return {
            "id": "q_predict_output", "kind": "predict_output", "input": inp,
            "prompt": (f"Với chính mã bạn đã nộp, lời gọi {call} trả về giá trị gì? "
                       f"(Nhập giá trị Python/JSON, ví dụ -1 hoặc [0, 1]; nếu hàm phát sinh lỗi, nhập: lỗi)"),
            "accepted": accepted, "explanation": explanation,
        }

    @classmethod
    def build_challenge(cls, task_id: str, function_name: str, student_code: Optional[str],
                        public_inputs: List[Any], rng: Optional[random.Random] = None) -> Optional[Dict[str, Any]]:
        """Return a full (server-side) challenge spec, or None when nothing can be generated."""
        rng = rng or random.SystemRandom()
        templates = cls.PREDEFINED_CHALLENGES.get(task_id) or []
        tpl = rng.choice(templates) if templates else None
        questions = [dict(q, kind="trace") for q in (tpl["questions"] if tpl else [])]
        pq = cls.predict_output_question(task_id, function_name, student_code or "", public_inputs, rng)
        if pq:
            questions.append(pq)
        if not questions:
            return None
        return {
            "template_id": tpl["template_id"] if tpl else "PREDICT_OUTPUT_ONLY",
            "title": tpl["title"] if tpl else f"Thử thách Mental Execution cho hàm {function_name}()",
            "problem_context": tpl["problem_context"] if tpl else "Dự đoán đầu ra của chính hàm bạn đã nộp.",
            "description": (tpl["description"] if tpl else "") + (
                " Câu cuối yêu cầu dự đoán đầu ra của CHÍNH mã bạn đã nộp." if pq else ""),
            "questions": questions,
        }

    @staticmethod
    def public_view(challenge_id: str, task_id: str, spec: Dict[str, Any]) -> Dict[str, Any]:
        qs = spec["questions"]
        return {
            "challenge_id": challenge_id, "task_id": task_id, "title": spec["title"],
            "problem_context": spec["problem_context"], "description": spec["description"],
            "questions": [{"id": q["id"], "prompt": q["prompt"], "kind": q.get("kind", "trace")} for q in qs],
            "total_questions": len(qs),
            "pedagogical_purpose": ("Chứng minh mức độ hiểu bản chất thuật toán và tránh sao chép máy móc "
                                    "code sinh bởi AI (AI Over-reliance prevention)."),
        }

    @staticmethod
    def verify_answers(spec: Dict[str, Any], answers: Dict[str, Any], pass_percent: float = 75.0) -> Dict[str, Any]:
        questions = spec["questions"]
        correct = 0
        predict_ok = True
        items = []
        for q in questions:
            given = answers.get(q["id"], "")
            accepted = {normalize_answer(a) for a in q["accepted"]} | set(q["accepted"])
            norm = normalize_answer(given)
            ok = bool(norm) and norm in accepted
            if q.get("kind") == "predict_output" and not ok:
                predict_ok = False
            correct += int(ok)
            items.append({"question_id": q["id"], "status": "CORRECT" if ok else "INCORRECT",
                          "student_answer": str(given)[:200],
                          "explanation": q["explanation"] if ok else "Chưa chính xác. Hãy chạy lại từng bước trên giấy."})
        total = len(questions)
        score = round(100.0 * correct / max(total, 1), 1)
        passed = score >= pass_percent and predict_ok
        return {
            "passed": passed, "score_percent": score, "correct_count": correct, "total_questions": total,
            "feedback_items": items,
            "message": (
                "✓ Xuất sắc! Bạn đã hoàn thành thử thách Code Tracing và chứng minh được mức độ hiểu "
                "từng bước chạy của đoạn mã. Bạn có thể nộp lại bài."
                if passed else
                f"✗ Bạn chưa vượt qua thử thách Code Tracing (cần đúng tối thiểu {pass_percent:.0f}% và đúng câu dự đoán đầu ra). "
                "Hãy yêu cầu một thử thách mới và thử lại."
            ),
        }
