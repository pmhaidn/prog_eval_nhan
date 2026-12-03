# -*- coding: utf-8 -*-
"""
AI DEPENDENCY & AFFECTIVE TELEMETRY DETECTOR
Phát hiện Phụ thuộc AI (Copy-Paste > 85%) và Nhận diện Cảm xúc Bối rối/Nản chí Không xâm lấn
Tenant: prog_eval_agent | NCS Nguyễn Trọng Nhân
Đại học Sư phạm - Đại học Đà Nẵng
"""

import re
import difflib
from typing import Dict, Any, List, Optional, Tuple


class AIDependencyDetector:
    """
    Phân tích telemetry thao tác gõ/dán code trong Web IDE:
    - Tính toán tỷ lệ tự biên tập: student_self_edit_ratio (0.0 - 1.0)
    - Đo độ tương đồng với code AI: ai_prompt_copy_paste_similarity (0.0 - 1.0)
    - Nhận diện trạng thái cảm xúc không xâm lấn (Affective State): Flow, Confused, Frustrated
    """

    # Ngưỡng phát hiện
    AI_SIMILARITY_THRESHOLD = 0.85     # > 85% tương đồng với AI
    SELF_EDIT_LOW_THRESHOLD = 0.15     # < 15% tự gõ/chỉnh sửa
    AFFECT_SLOW_THRESHOLD_SEC = 150.0  # Debug quá 150s (2.5 phút) bế tắc
    HESITATION_PAUSE_SEC = 45.0        # Ngập ngừng quá 45s không thao tác

    @classmethod
    def calculate_self_edit_ratio(
        cls,
        keystrokes: int,
        pasted_chars: int,
        total_code_length: int,
        typed_chars: int = 0,
        backspace_count: int = 0,
        pasted_snippets: Optional[List[str]] = None,
        current_code: str = ""
    ) -> float:
        """
        Tính toán student_self_edit_ratio.
        Nếu sinh viên paste đoạn code lớn rồi hầu như không gõ thêm hoặc sửa -> ratio rất thấp (< 0.15).
        Nếu sinh viên gõ từng ký tự hoặc sửa đổi đáng kể đoạn paste -> ratio tăng lên.
        """
        if total_code_length <= 0 and keystrokes <= 0:
            return 1.0

        # Nếu không có thao tác dán nào, tỷ lệ tự gõ là 100%
        if pasted_chars <= 0:
            return 1.0

        # Tính toán mức độ chỉnh sửa trên đoạn code đã paste
        edit_effort_on_paste = 0.0
        if pasted_snippets and current_code:
            combined_paste = "\n".join(pasted_snippets)
            if combined_paste.strip():
                # Tỷ lệ biến đổi so với đoạn code gốc đã dán
                matcher = difflib.SequenceMatcher(None, combined_paste.strip(), current_code.strip())
                paste_retention = matcher.ratio()  # 1.0 nếu giữ nguyên hoàn toàn
                edit_effort_on_paste = max(0.0, 1.0 - paste_retention)

        # Trọng số: phím gõ thường + phím xóa/sửa + biến đổi trên code paste
        effective_typed = typed_chars if typed_chars > 0 else (keystrokes - (1 if pasted_chars > 0 else 0))
        effective_typed = max(0, effective_typed)

        # Tổng lượng ký tự tác động (gõ + dán + nỗ lực sửa)
        total_interaction = effective_typed + pasted_chars

        if total_interaction <= 0:
            return 1.0

        # Công thức tỷ lệ tự gõ chuẩn hóa có tính đến nỗ lực sửa đổi code dán
        base_ratio = effective_typed / total_interaction
        augmented_ratio = base_ratio + (edit_effort_on_paste * 0.4)

        return min(1.0, max(0.0, round(augmented_ratio, 3)))

    @classmethod
    def normalize_code_for_comparison(cls, code: str) -> str:
        """
        Chuẩn hóa code để so sánh ngữ nghĩa cấu trúc: loại bỏ comment, khoảng trắng thừa, dòng trống.
        """
        if not code:
            return ""
        # Bỏ comments dạng #
        lines = []
        for line in code.splitlines():
            line_clean = re.sub(r'#.*$', '', line).rstrip()
            if line_clean.strip():
                lines.append(line_clean)
        clean_text = "\n".join(lines)
        # Chuẩn hóa khoảng trắng
        clean_text = re.sub(r'[ \t]+', ' ', clean_text)
        return clean_text.strip()

    @classmethod
    def calculate_ai_similarity(
        cls,
        student_code: str,
        ai_generated_code: Optional[str] = None,
        reference_solutions: Optional[List[str]] = None,
        pasted_snippets: Optional[List[str]] = None
    ) -> float:
        """
        Tính toán ai_prompt_copy_paste_similarity giữa bài nộp của sinh viên với:
        1. Code AI vừa sinh từ câu hỏi hỗ trợ (ai_generated_code)
        2. Các đoạn code được paste từ clipboard (pasted_snippets)
        3. Lời giải mẫu chuẩn AI (reference_solutions)
        """
        student_norm = cls.normalize_code_for_comparison(student_code)
        if not student_norm:
            return 0.0

        candidates = []
        if ai_generated_code:
            candidates.append(ai_generated_code)
        if pasted_snippets:
            candidates.extend(pasted_snippets)
        if reference_solutions:
            candidates.extend(reference_solutions)

        if not candidates:
            return 0.0

        max_sim = 0.0
        for cand in candidates:
            cand_norm = cls.normalize_code_for_comparison(cand)
            if not cand_norm:
                continue

            # Sử dụng difflib SequenceMatcher để đo tỷ lệ trùng khớp dãy ký tự
            matcher = difflib.SequenceMatcher(None, student_norm, cand_norm)
            sim_ratio = matcher.ratio()

            # Token-based Jaccard similarity (chống đổi tên biến đơn giản)
            tokens_student = set(re.findall(r'\b[a-zA-Z_]\w*\b', student_norm))
            tokens_cand = set(re.findall(r'\b[a-zA-Z_]\w*\b', cand_norm))
            if tokens_student and tokens_cand:
                jaccard = len(tokens_student & tokens_cand) / len(tokens_student | tokens_cand)
                # Kết hợp tỷ lệ chuỗi (70%) và tỷ lệ từ khóa/token (30%)
                combined_sim = (0.7 * sim_ratio) + (0.3 * jaccard)
            else:
                combined_sim = sim_ratio

            if combined_sim > max_sim:
                max_sim = combined_sim

        return min(1.0, max(0.0, round(max_sim, 3)))

    @classmethod
    def extract_code_segments(cls, text: str) -> List[str]:
        """Fenced code blocks of an LLM response plus the whole response."""
        if not text:
            return []
        blocks = re.findall(r"```(?:[a-zA-Z0-9_+-]*)\n?(.*?)```", text, flags=re.S)
        return [b for b in blocks if b.strip()] + [text]

    @classmethod
    def max_similarity_to_responses(cls, student_code: str, responses: List[str]) -> float:
        """ai_prompt_copy_paste_similarity (server-side): max difflib ratio between the normalised
        submitted code and any LLM response (or code block in it) this student received for the task."""
        student_norm = cls.normalize_code_for_comparison(student_code)
        if not student_norm:
            return 0.0
        best = 0.0
        for resp in responses or []:
            for seg in cls.extract_code_segments(resp or ""):
                cand = cls.normalize_code_for_comparison(seg)
                if not cand:
                    continue
                best = max(best, difflib.SequenceMatcher(None, student_norm, cand).ratio())
        return min(1.0, max(0.0, round(best, 3)))

    @classmethod
    def detect_affective_state(
        cls,
        debug_duration_sec: float,
        idle_hesitation_sec: float = 0.0,
        consecutive_errors: int = 0,
        run_count: int = 0,
        backspace_ratio: float = 0.0
    ) -> Dict[str, Any]:
        """
        Nhận diện trạng thái cảm xúc không xâm lấn (Non-Intrusive Affect Detection)
        dựa trên telemetry tương tác trong Web IDE:
        - ENGAGED_FLOW: Đang tập trung, tương tác ổn định, debug trong tầm kiểm soát.
        - CONFUSED_STRUGGLING: Bối rối, ngập ngừng lâu (>45s) hoặc gặp lỗi liên tiếp 2 lần.
        - FRUSTRATED_STUCK: Nản chí, bế tắc debug kéo dài (>150s) hoặc 3+ lần lỗi liên tiếp.
        """
        state = "ENGAGED_FLOW"
        empathy_message = ""
        should_intervene = False
        intervention_tier = "NONE"

        # 1. Phát hiện trạng thái Bế tắc / Nản chí (FRUSTRATED_STUCK)
        if debug_duration_sec >= cls.AFFECT_SLOW_THRESHOLD_SEC or consecutive_errors >= 3:
            state = "FRUSTRATED_STUCK"
            should_intervene = True
            intervention_tier = "SCAFFOLDING_TIER_2_ALGORITHMIC"
            empathy_message = (
                f"Hệ thống nhận diện bạn đang gặp thử thách khi gỡ lỗi kéo dài ({int(debug_duration_sec)}s, "
                f"{consecutive_errors} lần chưa đạt). Đừng nản lòng! Bạn có thể xem lại bảng theo dõi giá trị biến "
                f"hoặc chuyển sang xem gợi ý phân rã thuật toán để tháo gỡ điểm nghẽn."
            )

        # 2. Phát hiện trạng thái Bối rối / Lúng túng (CONFUSED_STRUGGLING)
        elif idle_hesitation_sec >= cls.HESITATION_PAUSE_SEC or (consecutive_errors >= 2 and debug_duration_sec > 60):
            state = "CONFUSED_STRUGGLING"
            should_intervene = True
            intervention_tier = "SCAFFOLDING_TIER_1_CONCEPTUAL"
            empathy_message = (
                f"Hệ thống nhận thấy bạn đang dừng lại suy nghĩ khá lâu ({int(idle_hesitation_sec)}s) hoặc gặp lỗi kiểm thử. "
                f"Gợi ý: Hãy kiểm tra các điều kiện dừng của vòng lặp và kiểu dữ liệu trả về."
            )

        # 3. Trạng thái bình thường / Tập trung dòng chảy
        else:
            state = "ENGAGED_FLOW"
            empathy_message = "Sinh viên đang duy trì trạng thái tập trung tốt trong tiến trình giải quyết bài toán."

        return {
            "affective_state": state,
            "debug_duration_sec": round(debug_duration_sec, 1),
            "idle_hesitation_sec": round(idle_hesitation_sec, 1),
            "consecutive_errors": consecutive_errors,
            "affect_slow_triggered": debug_duration_sec >= cls.AFFECT_SLOW_THRESHOLD_SEC,
            "should_intervene": should_intervene,
            "intervention_tier": intervention_tier,
            "pedagogical_empathy_scaffold": empathy_message
        }
