# -*- coding: utf-8 -*-
"""
TRỢ GIẢNG AI SOCRATIC (scaffolding_agent + pedagogical_guard)

* Câu trả lời đi qua ``packages.common.llm_gateway.chat`` với system prompt lấy từ
  ``tenant_config/prompts/agent_prompts.json`` (pedagogical_guard + scaffolding_agent) và ngữ cảnh
  bài toán (tiêu đề, đề bài, mã hiện tại của sinh viên).
* ``no_code_output_filter`` thực thi RULE_NO_DIRECT_CODE_SOLUTION: chặn câu trả lời có khối mã
  (```), >= 4 dòng trông như câu lệnh Python, hoặc định nghĩa ``def <tên hàm của bài>``.
  Khi bị chặn (hoặc không có LLM) hệ thống trả lời bằng mẫu Socratic theo bậc giàn giáo, riêng cho
  từng bài (không dùng chung mã giả tìm kiếm nhị phân).
* Không bao giờ gửi lời giải mẫu (reference_solution) cho LLM hay trình duyệt.
"""

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from packages.common.llm_gateway import PromptLibrary
from .pedagogical_guard import HINT_1, HINT_2, HINT_3, PedagogicalRuleGuard

PROMPTS_PATH = Path(__file__).resolve().parents[2] / "tenant_config" / "prompts" / "agent_prompts.json"
MAX_CODE_IN_PROMPT = 6000

CODE_REQUEST_KEYWORDS = ("cho xin code", "giải hộ", "giai ho", "viết code giúp", "viet code giup", "cho đáp án",
                         "full code", "code hoàn chỉnh", "code giải sẵn", "lời giải hoàn chỉnh", "viết hộ")

_PY_STATEMENT = re.compile(
    r"^\s*(def\s+\w+\s*\(|class\s+\w+|for\s+.+\s+in\s+.+:|while\s+.+:|if\s+.+:|elif\s+.+:|else\s*:|try\s*:|"
    r"except\b.*:|return\b|yield\b|import\s+\w+|from\s+\w+\s+import\b|print\s*\(|"
    r"[A-Za-z_][\w\.]*(\[[^\]]*\])?(\s*,\s*[A-Za-z_]\w*)*\s*(=|\+=|-=|\*=|/=|//=)\s*\S|"
    r"[A-Za-z_][\w\.]*\.(append|extend|insert|pop|add|update|sort)\s*\()")

_COMPILED_STATEMENT = re.compile(
    r"^\s*(#include\s*<|using\s+namespace\b|public\s+(class|int|int\[\]|void|boolean)\b|"
    r"vector\s*<|int\s+\w+\s*[=;(]|for\s*\(|while\s*\(|if\s*\(|return\s+[^;]+;)")


def looks_like_python_line(line: str) -> bool:
    s = line.strip()
    if not s or s.startswith("#") or s.startswith("//"):
        return False
    return bool(_PY_STATEMENT.match(line) or _COMPILED_STATEMENT.match(line))


def make_no_code_output_filter(function_name: str, max_code_like_lines: int = 3) -> Callable[[str], Optional[str]]:
    fn_pat = re.compile(
        r"\b(def|int|int\[\]|vector<int>)\s+" + re.escape(function_name or "__none__") + r"\s*\("
    ) if function_name else None

    def _filter(text: str) -> Optional[str]:
        t = text or ""
        if "```" in t:
            return "RULE_NO_DIRECT_CODE_SOLUTION: code block"
        if fn_pat and fn_pat.search(t):
            return "RULE_NO_DIRECT_CODE_SOLUTION: defines task function"
        n = sum(1 for line in t.splitlines() if looks_like_python_line(line))
        if n > max_code_like_lines:
            return f"RULE_NO_DIRECT_CODE_SOLUTION: {n} python-like lines"
        return None
    return _filter


def no_code_output_filter(function_name: str) -> Callable[[str], Optional[str]]:
    max_lines = int(PedagogicalRuleGuard.param("RULE_NO_DIRECT_CODE_SOLUTION", "max_code_like_lines", 3))
    return make_no_code_output_filter(function_name, max_lines)


def is_code_request(prompt_text: str, request_type: Optional[str]) -> bool:
    low = (prompt_text or "").lower()
    return request_type == "request_code" or any(k in low for k in CODE_REQUEST_KEYWORDS)


TIER_GUIDANCE = {
    HINT_1: ("Bậc giàn giáo hiện tại: HINT_1_CONCEPTUAL – chỉ gợi ý định hướng tư duy: làm rõ đầu vào/đầu ra, "
             "ràng buộc, ý tưởng cấu trúc dữ liệu; đặt 1–2 câu hỏi Socratic."),
    HINT_2: ("Bậc giàn giáo hiện tại: HINT_2_ALGORITHMIC – có thể mô tả các bước giải thuật bằng lời (mã giả "
             "bằng tiếng Việt, không dùng cú pháp Python), kèm câu hỏi để sinh viên tự kiểm tra."),
    HINT_3: ("Bậc giàn giáo hiện tại: HINT_3_ERROR_LOCALIZATION – giúp sinh viên định vị vùng lỗi logic trong mã "
             "của chính họ (nêu dòng/biểu thức đáng nghi, trường hợp đầu vào làm sai), bằng câu hỏi phản tư; "
             "không viết lại mã đúng."),
}


def system_prompt(prompts: PromptLibrary, tier: str) -> str:
    guard = prompts.system_prompt("pedagogical_guard",
                                  "Không làm hộ toàn bộ mã nguồn; chuyển sang gợi ý mã giả và câu hỏi Socratic.")
    scaff = prompts.system_prompt("scaffolding_agent", "Tuyệt đối không viết code hoàn chỉnh thay sinh viên.")
    return "\n\n".join([
        "Bạn là trợ giảng lập trình Socratic cho sinh viên Sư phạm Tin học (tiếng Việt).",
        "[pedagogical_guard] " + guard,
        "[scaffolding_agent] " + scaff,
        TIER_GUIDANCE.get(tier, TIER_GUIDANCE[HINT_1]),
        ("Quy tắc bắt buộc RULE_NO_DIRECT_CODE_SOLUTION: KHÔNG viết khối mã (```), KHÔNG viết quá 3 dòng "
         "câu lệnh Python, KHÔNG định nghĩa hàm của bài toán. Trả lời ngắn gọn (tối đa ~150 từ)."),
    ])


def user_message(task, student_code: str, prompt_text: str, last_run: Optional[Dict[str, Any]] = None) -> str:
    code = (student_code or "")[:MAX_CODE_IN_PROMPT]
    parts = [
        f"Bài toán: {task.title}",
        f"Hàm cần viết: {task.function_name}",
        f"Đề bài:\n{task.description}",
        f"Đầu vào: {task.input_format}\nĐầu ra: {task.output_format}\nRàng buộc: {task.constraints}",
        f"Mã hiện tại của sinh viên:\n{code if code.strip() else '(chưa có)'}",
    ]
    if last_run:
        parts.append("Kết quả lần chạy gần nhất (test công khai): " + json.dumps(last_run, ensure_ascii=False)[:1500])
    parts.append(f"Câu hỏi của sinh viên: {prompt_text}")
    return "\n\n".join(parts)


def _outline(task) -> Dict[str, List[str]]:
    try:
        d = json.loads(task.hint_outline or "{}")
        return d if isinstance(d, dict) else {}
    except (ValueError, TypeError):
        return {}


def template_reply(task, tier: str, code_request: bool, last_run: Optional[Dict[str, Any]] = None) -> str:
    """Task-specific Socratic fallback (natural language only; passes the no-code filter)."""
    outline = _outline(task)
    hints = []
    try:
        hints = json.loads(task.edge_case_hints or "[]")
    except ValueError:
        pass
    lines: List[str] = []
    if code_request:
        lines.append("Theo quy tắc sư phạm RULE_NO_DIRECT_CODE_SOLUTION, trợ lý không cung cấp mã nguồn giải sẵn. "
                     "Mình sẽ cùng bạn phân rã bài toán để bạn tự cài đặt trên Web IDE.")
    lines.append(f"Bài '{task.title}' – hàm {task.function_name}: đầu vào {task.input_format}; đầu ra {task.output_format}.")
    concept = outline.get("concept") or [
        "Hãy diễn đạt bằng lời: với một ví dụ nhỏ, kết quả đúng là gì và vì sao?",
        f"Ràng buộc '{task.constraints}' gợi ý độ phức tạp nào là chấp nhận được?",
    ]
    if tier == HINT_1:
        lines.append("Gợi ý định hướng (Hint 1):")
        lines += [f"- {q}" for q in concept[:3]]
    elif tier == HINT_2:
        lines.append("Gợi ý các bước giải thuật bằng lời (Hint 2):")
        steps = outline.get("algorithm") or concept
        lines += [f"{i}. {s}" for i, s in enumerate(steps[:6], 1)]
        lines.append("Bạn hãy tự chuyển từng bước trên thành câu lệnh Python và chạy thử với test mẫu.")
    else:
        lines.append("Định vị lỗi (Hint 3) – hãy tự trả lời các câu hỏi sau với mã của bạn:")
        failing = None
        if last_run:
            failing = next((r for r in last_run.get("failed_public_tests", []) if r), None)
            if last_run.get("message"):
                lines.append(f"- Lần chạy gần nhất báo: {last_run['message'][:200]}. Dòng nào gây ra thông báo này?")
        if failing:
            lines.append(f"- Với đầu vào {json.dumps(failing.get('input_args'), ensure_ascii=False)}, hãy lần theo từng biến: "
                         f"hàm của bạn trả về gì và vì sao khác kết quả mong đợi?")
        lines += [f"- {q}" for q in (outline.get("debug") or [
            "Điều kiện dừng của vòng lặp/đệ quy có bao phủ mọi trường hợp không?",
            "Giá trị trả về khi không tìm thấy kết quả đã đúng định dạng đầu ra chưa?"])[:3]]
    if hints:
        lines.append(f"Đừng quên kiểm thử biên, ví dụ: {hints[0]}")
    return "\n".join(lines)
