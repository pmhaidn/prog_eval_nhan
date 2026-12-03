# -*- coding: utf-8 -*-
"""
PEDAGOGICAL RULE GUARD
Bộ 4 Quy tắc Sư phạm Chống Lệ thuộc AI & Thúc đẩy Tư duy Kiểm thử Biên
Tenant: prog_eval_agent | NCS Nguyễn Trọng Nhân

Nguồn sự thật: ``tenant_config/rules/pedagogical_rules.json`` (severity, intervention, message,
``params`` ngưỡng). Danh sách ``_BUILTIN_RULES`` chỉ dùng khi tệp cấu hình không đọc được.
"""

import copy
import json
import os
from pathlib import Path
from typing import Dict, Any, List, Optional

RULES_PATH = Path(os.getenv("PROG_EVAL_RULES_PATH") or
                  Path(__file__).resolve().parents[2] / "tenant_config" / "rules" / "pedagogical_rules.json")

_BUILTIN_RULES = [
    {"rule_id": "RULE_NO_DIRECT_CODE_SOLUTION", "severity": "CRITICAL",
     "intervention": "BLOCK_CODE_AND_SWITCH_TO_PSEUDOCODE", "params": {"max_code_like_lines": 3},
     "message": "Tác nhân AI không cung cấp toàn bộ mã nguồn giải sẵn; chuyển sang gợi ý tư duy/mã giả/câu hỏi Socratic."},
    {"rule_id": "RULE_AI_DEPENDENCY_WARNING", "severity": "HIGH", "intervention": "TRIGGER_CODE_TRACING_CHALLENGE",
     "params": {"similarity_threshold": 0.85, "self_edit_threshold": 0.15, "tracing_pass_percent": 75},
     "message": "Cảnh báo phụ thuộc AI: yêu cầu thực hiện bài tập Code Tracing / Mental Execution."},
    {"rule_id": "RULE_MANDATORY_EDGE_CASE_TEST", "severity": "MEDIUM", "intervention": "PROMPT_EDGE_CASE_CREATION",
     "params": {"min_pass_ratio": 1.0, "min_custom_edge_tests": 2},
     "message": "Cần bổ sung ít nhất 2 test case biên tự tạo trước khi được công nhận mức Đạt."},
    {"rule_id": "RULE_SCAFFOLDING_TIER_CONTROL", "severity": "INFO", "intervention": "ESCALATE_TO_HINT_2_ALGORITHMIC",
     "params": {"hint2_after_stuck_attempts": 3, "hint3_after_stuck_attempts": 5},
     "message": "Nâng bậc giàn giáo từ Gợi ý khái niệm (Hint 1) lên Gợi ý phân tích bước giải thuật (Hint 2)."},
]

_NAMES = {
    "RULE_NO_DIRECT_CODE_SOLUTION": "Chặn giải hộ code nguyên khối",
    "RULE_AI_DEPENDENCY_WARNING": "Cảnh báo phụ thuộc AI (AI Over-reliance)",
    "RULE_MANDATORY_EDGE_CASE_TEST": "Bắt buộc thiết kế kiểm thử biên (Edge Case Testing)",
    "RULE_SCAFFOLDING_TIER_CONTROL": "Điều phối giàn giáo thích ứng",
}

HINT_1 = "HINT_1_CONCEPTUAL"
HINT_2 = "HINT_2_ALGORITHMIC"
HINT_3 = "HINT_3_ERROR_LOCALIZATION"


def load_rules(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    p = Path(path or RULES_PATH)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        rules = data.get("rules") if isinstance(data, dict) else None
        if rules:
            out = []
            for r in rules:
                r = dict(r)
                r.setdefault("name", _NAMES.get(r.get("rule_id"), r.get("rule_id")))
                builtin = next((b for b in _BUILTIN_RULES if b["rule_id"] == r.get("rule_id")), {})
                r["params"] = {**builtin.get("params", {}), **(r.get("params") or {})}
                out.append(r)
            return out
    except (OSError, ValueError):
        pass
    return [dict(r, name=_NAMES[r["rule_id"]]) for r in copy.deepcopy(_BUILTIN_RULES)]


class PedagogicalRuleGuard:
    """Rà soát và kích hoạt các can thiệp sư phạm tự động theo pedagogical_rules.json."""

    RULES = load_rules()

    @classmethod
    def rule(cls, rule_id: str) -> Dict[str, Any]:
        return next(r for r in cls.RULES if r["rule_id"] == rule_id)

    @classmethod
    def param(cls, rule_id: str, key: str, default: Any = None) -> Any:
        try:
            return cls.rule(rule_id).get("params", {}).get(key, default)
        except StopIteration:
            return default

    @classmethod
    def min_edge_tests(cls) -> int:
        return int(cls.param("RULE_MANDATORY_EDGE_CASE_TEST", "min_custom_edge_tests", 2))

    @classmethod
    def scaffolding_tier_for(cls, stuck_attempts: int) -> str:
        h2 = int(cls.param("RULE_SCAFFOLDING_TIER_CONTROL", "hint2_after_stuck_attempts", 3))
        h3 = int(cls.param("RULE_SCAFFOLDING_TIER_CONTROL", "hint3_after_stuck_attempts", 5))
        if stuck_attempts >= h3:
            return HINT_3
        if stuck_attempts >= h2:
            return HINT_2
        return HINT_1

    @classmethod
    def is_ai_dependency(cls, similarity: float, self_edit_ratio: float) -> bool:
        sim_t = float(cls.param("RULE_AI_DEPENDENCY_WARNING", "similarity_threshold", 0.85))
        edit_t = float(cls.param("RULE_AI_DEPENDENCY_WARNING", "self_edit_threshold", 0.15))
        return similarity > sim_t and self_edit_ratio < edit_t

    @classmethod
    def _alert(cls, rule_id: str, **extra) -> Dict[str, Any]:
        r = cls.rule(rule_id)
        base = {"rule_id": r["rule_id"], "name": r.get("name"), "severity": r["severity"],
                "intervention": r["intervention"], "message": r["message"]}
        base.update(extra)
        return base

    @classmethod
    def evaluate_rules(cls, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Đánh giá các điều kiện và trả về danh sách cảnh báo / can thiệp được kích hoạt."""
        alerts = []

        test_passed_ratio = float(context.get("test_cases_passed_ratio", 0.0))
        custom_edge_count = int(context.get("custom_edge_tests_created", 0))
        copy_paste_sim = float(context.get("ai_prompt_copy_paste_similarity", 0.0))
        self_edit_ratio = float(context.get("student_self_edit_ratio", 1.0))
        request_type = context.get("student_request_type", "")
        ai_full_code = bool(context.get("ai_response_contains_full_code", False))
        stuck_attempts = int(context.get("student_stuck_attempts", 0))
        scaffolding_tier = context.get("current_scaffolding_tier", HINT_1)

        # 1. RULE_MANDATORY_EDGE_CASE_TEST
        p = cls.rule("RULE_MANDATORY_EDGE_CASE_TEST")["params"]
        min_edges = int(p.get("min_custom_edge_tests", 2))
        if test_passed_ratio >= float(p.get("min_pass_ratio", 1.0)) and custom_edge_count < min_edges:
            alerts.append(cls._alert(
                "RULE_MANDATORY_EDGE_CASE_TEST",
                message=(
                    f"Yêu cầu phát triển năng lực kiểm thử: Bài nộp đã vượt qua 100% test case chuẩn, nhưng bạn mới có "
                    f"{custom_edge_count}/{min_edges} test biên hợp lệ (khác nhau, khác test mẫu, kết quả mong đợi đúng). "
                    f"Sinh viên ngành Sư phạm Tin học cần tự tạo tối thiểu {min_edges} test biên (mảng rỗng, giá trị âm, "
                    f"cực trị, trùng lặp...) để chứng minh tư duy phản biện và bao quát bài toán."
                ),
                required_action=f"Bổ sung ít nhất {min_edges} custom edge tests hợp lệ trước khi hoàn tất nộp bài.",
                missing_count=max(0, min_edges - custom_edge_count),
            ))

        # 2. RULE_NO_DIRECT_CODE_SOLUTION
        if ai_full_code and request_type in ['giai_bai_ho', 'viet_code_giup', 'cho_xin_code']:
            alerts.append(cls._alert("RULE_NO_DIRECT_CODE_SOLUTION",
                                     required_action="Chuyển sang chế độ gợi ý mã giả và câu hỏi Socratic."))

        # 3. RULE_AI_DEPENDENCY_WARNING
        code_tracing_passed = bool(context.get("code_tracing_passed", False))
        if cls.is_ai_dependency(copy_paste_sim, self_edit_ratio):
            if code_tracing_passed:
                alerts.append(cls._alert(
                    "RULE_AI_DEPENDENCY_WARNING", severity="INFO", intervention="CODE_TRACING_VERIFIED",
                    status="RESOLVED",
                    message="Sinh viên đã chứng minh năng lực hiểu bản chất thuật toán qua bài tập Code Tracing / Mental Execution thành công.",
                    required_action="Đã hoàn tất chứng minh năng lực."))
            else:
                alerts.append(cls._alert(
                    "RULE_AI_DEPENDENCY_WARNING", status="ACTIVE_BLOCKING",
                    message=(
                        f"Cảnh báo phụ thuộc AI (AI Over-reliance): Đoạn mã có độ tương đồng {round(copy_paste_sim * 100, 1)}% "
                        f"với phản hồi của trợ lý AI và tỷ lệ tự gõ chỉ đạt {round(self_edit_ratio * 100, 1)}%. "
                        f"Theo quy tắc sư phạm, bạn cần vượt qua thử thách Code Tracing (chạy từng dòng mã bằng trí não) "
                        f"để chứng minh bạn thực sự hiểu đoạn mã này trước khi được nộp bài."
                    ),
                    required_action="Thực hiện thử thách Code Tracing (giải thích từng bước chạy của đoạn mã)."))

        # 4. RULE_SCAFFOLDING_TIER_CONTROL (condition from tenant config: stuck >= N and tier == HINT_1)
        h2 = int(cls.param("RULE_SCAFFOLDING_TIER_CONTROL", "hint2_after_stuck_attempts", 3))
        if stuck_attempts >= h2 and scaffolding_tier == HINT_1:
            alerts.append(cls._alert(
                "RULE_SCAFFOLDING_TIER_CONTROL",
                message=(f"Nâng cấp giàn giáo sư phạm: Sinh viên đã gặp bế tắc sau {stuck_attempts} lần chạy/nộp chưa đạt liên tiếp. "
                         f"Hệ thống nâng bậc hỗ trợ từ Gợi ý khái niệm (Hint 1) lên Gợi ý phân tích bước giải thuật (Hint 2)."),
                next_tier=HINT_2))

        return alerts
