# -*- coding: utf-8 -*-
"""
PEDAGOGICAL RULE GUARD
Bộ 4 Quy tắc Sư phạm Chống Lệ thuộc AI & Thúc đẩy Tư duy Kiểm thử Biên
Tenant: prog_eval_agent | NCS Nguyễn Trọng Nhân
"""

from typing import Dict, Any, List, Optional


class PedagogicalRuleGuard:
    """
    Rà soát và kích hoạt các can thiệp sư phạm tự động theo đặc tả pedagogical_rules.json.
    """

    RULES = [
        {
            "rule_id": "RULE_NO_DIRECT_CODE_SOLUTION",
            "name": "Chặn giải hộ code nguyên khối",
            "severity": "CRITICAL",
            "intervention": "BLOCK_CODE_AND_SWITCH_TO_PSEUDOCODE",
            "message": "Vi phạm nguyên tắc sư phạm cốt lõi: Tác nhân AI tuyệt đối không cung cấp toàn bộ đoạn mã nguồn giải sẵn cho sinh viên. Hệ thống chuyển sang hướng dẫn tư duy phân rã giải thuật, cung cấp mã giả (pseudocode) hoặc câu hỏi phản tư Socratic."
        },
        {
            "rule_id": "RULE_AI_DEPENDENCY_WARNING",
            "name": "Cảnh báo phụ thuộc AI (AI Over-reliance)",
            "severity": "HIGH",
            "intervention": "TRIGGER_CODE_TRACING_CHALLENGE",
            "message": "Cảnh báo phụ thuộc AI (AI Over-reliance): Tỉ lệ tương đồng với code do AI sinh quá 85% và sinh viên hầu như không có thao tác tự chỉnh sửa. Yêu cầu sinh viên thực hiện bài tập giải thích dòng mã (Code Tracing / Mental Execution) để chứng minh mức độ hiểu bài."
        },
        {
            "rule_id": "RULE_MANDATORY_EDGE_CASE_TEST",
            "name": "Bắt buộc thiết kế kiểm thử biên (Edge Case Testing)",
            "severity": "MEDIUM",
            "intervention": "PROMPT_EDGE_CASE_CREATION",
            "message": "Yêu cầu phát triển năng lực kiểm thử: Bài nộp chỉ vượt qua các test case mẫu có sẵn. Sinh viên cần bổ sung ít nhất 2 test case tự tạo cho các trường hợp đặc biệt (danh sách rỗng, số âm, giá trị cực đại) trước khi được công nhận mức Đạt."
        },
        {
            "rule_id": "RULE_SCAFFOLDING_TIER_CONTROL",
            "name": "Điều phối giàn giáo thích ứng",
            "severity": "INFO",
            "intervention": "ESCALATE_TO_HINT_2_ALGORITHMIC",
            "message": "Nâng cấp giàn giáo sư phạm: Sinh viên đã gặp bế tắc sau 3 lần thử nghiệm không thành công. Hệ thống tự động nâng bậc hỗ trợ từ Gợi ý khái niệm (Hint 1) lên Gợi ý phân tích bước giải thuật (Hint 2)."
        }
    ]

    @classmethod
    def evaluate_rules(cls, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Đánh giá các điều kiện và trả về danh sách các cảnh báo / can thiệp được kích hoạt.
        """
        alerts = []

        test_passed_ratio = float(context.get("test_cases_passed_ratio", 0.0))
        custom_edge_count = int(context.get("custom_edge_tests_created", 0))
        copy_paste_sim = float(context.get("ai_prompt_copy_paste_similarity", 0.0))
        self_edit_ratio = float(context.get("student_self_edit_ratio", 1.0))
        request_type = context.get("student_request_type", "")
        ai_full_code = bool(context.get("ai_response_contains_full_code", False))
        stuck_attempts = int(context.get("student_stuck_attempts", 0))
        scaffolding_tier = context.get("current_scaffolding_tier", "HINT_1_CONCEPTUAL")

        # 1. RULE_MANDATORY_EDGE_CASE_TEST
        # Kích hoạt khi bài làm pass test chuẩn (>= 1.0) nhưng chưa tự tạo đủ ít nhất 2 test biên
        if test_passed_ratio >= 1.0 and custom_edge_count < 2:
            rule_def = next(r for r in cls.RULES if r["rule_id"] == "RULE_MANDATORY_EDGE_CASE_TEST")
            alerts.append({
                "rule_id": rule_def["rule_id"],
                "name": rule_def["name"],
                "severity": rule_def["severity"],
                "intervention": rule_def["intervention"],
                "message": (
                    f"Yêu cầu phát triển năng lực kiểm thử: Bài nộp đã vượt qua 100% test case chuẩn, nhưng bạn mới tạo "
                    f"{custom_edge_count}/2 test biên (custom edge cases). Sinh viên ngành Sư phạm Tin học cần tự tạo "
                    f"tối thiểu 2 test biên (mảng rỗng, giá trị âm, cực trị, trùng lặp...) để chứng minh tư duy phản biện và bao quát bài toán."
                ),
                "required_action": "Bổ sung ít nhất 2 custom edge tests trước khi hoàn tất nộp bài.",
                "missing_count": max(0, 2 - custom_edge_count)
            })

        # 2. RULE_NO_DIRECT_CODE_SOLUTION
        if ai_full_code and request_type in ['giai_bai_ho', 'viet_code_giup', 'cho_xin_code']:
            rule_def = next(r for r in cls.RULES if r["rule_id"] == "RULE_NO_DIRECT_CODE_SOLUTION")
            alerts.append({
                "rule_id": rule_def["rule_id"],
                "name": rule_def["name"],
                "severity": rule_def["severity"],
                "intervention": rule_def["intervention"],
                "message": rule_def["message"],
                "required_action": "Chuyển sang chế độ gợi ý mã giả và câu hỏi Socratic."
            })

        # 3. RULE_AI_DEPENDENCY_WARNING
        code_tracing_passed = bool(context.get("code_tracing_passed", False))
        if copy_paste_sim > 0.85 and self_edit_ratio < 0.15:
            rule_def = next(r for r in cls.RULES if r["rule_id"] == "RULE_AI_DEPENDENCY_WARNING")
            if code_tracing_passed:
                # Sinh viên đã hoàn thành thử thách Code Tracing, giải tỏa cảnh báo
                alerts.append({
                    "rule_id": rule_def["rule_id"],
                    "name": rule_def["name"],
                    "severity": "INFO",
                    "intervention": "CODE_TRACING_VERIFIED",
                    "status": "RESOLVED",
                    "message": "Sinh viên đã chứng minh năng lực hiểu bản chất thuật toán qua bài tập Code Tracing / Mental Execution thành công.",
                    "required_action": "Đã hoàn tất chứng minh năng lực."
                })
            else:
                # Chưa hoàn thành -> Chặn nộp bài và bắt buộc làm bài tập Code Tracing
                alerts.append({
                    "rule_id": rule_def["rule_id"],
                    "name": rule_def["name"],
                    "severity": rule_def["severity"],
                    "intervention": rule_def["intervention"],
                    "status": "ACTIVE_BLOCKING",
                    "message": (
                        f"Cảnh báo phụ thuộc AI (AI Over-reliance): Đoạn mã có độ tương đồng {round(copy_paste_sim * 100, 1)}% "
                        f"(> 85%) với code AI và tỷ lệ tự gõ chỉ đạt {round(self_edit_ratio * 100, 1)}% (< 15%). "
                        f"Theo quy tắc sư phạm, bạn bắt buộc phải vượt qua thử thách Code Tracing (chạy từng dòng mã bằng trí não) "
                        f"để chứng minh bạn thực sự hiểu đoạn mã này trước khi được nộp bài."
                    ),
                    "required_action": "Thực hiện thử thách Code Tracing (giải thích từng bước chạy của đoạn mã)."
                })

        # 4. RULE_SCAFFOLDING_TIER_CONTROL & Non-invasive Affect Support
        debug_duration_sec = float(context.get("debug_duration_sec", 0.0))
        affective_state = context.get("affective_state", "ENGAGED_FLOW")
        if (stuck_attempts >= 3 or debug_duration_sec >= 150.0 or affective_state == "FRUSTRATED_STUCK") and scaffolding_tier == "HINT_1_CONCEPTUAL":
            rule_def = next(r for r in cls.RULES if r["rule_id"] == "RULE_SCAFFOLDING_TIER_CONTROL")
            alerts.append({
                "rule_id": rule_def["rule_id"],
                "name": rule_def["name"],
                "severity": rule_def["severity"],
                "intervention": rule_def["intervention"],
                "message": (
                    f"Nâng cấp giàn giáo sư phạm thấu cảm: Hệ thống nhận diện sinh viên gặp bế tắc khi debug kéo dài "
                    f"({int(debug_duration_sec)}s) hoặc sau {stuck_attempts} lần lỗi. Tự động kích hoạt giàn giáo cấp 2 (Hint 2 - Phân rã bước giải thuật)."
                ),
                "next_tier": "HINT_2_ALGORITHMIC"
            })

        return alerts
