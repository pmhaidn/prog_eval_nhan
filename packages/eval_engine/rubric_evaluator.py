# -*- coding: utf-8 -*-
"""
RUBRIC EVALUATOR
Đánh giá mức độ năng lực sinh viên Sư phạm Tin học theo Khung chuẩn PROG-COMP-AI-SPTH-2026.
NCS Nguyễn Trọng Nhân
"""

import ast
from typing import Dict, Any, List


class RubricEvaluator:
    """
    Tính toán điểm năng lực đa chiều D1 - D6 dựa trên dữ liệu telemetry và sandbox results.
    """

    @classmethod
    def evaluate(
        cls,
        code_str: str,
        test_passed_ratio: float,
        custom_edge_count: int,
        edge_passed_ratio: float,
        execution_time_ms: float,
        self_edit_ratio: float = 1.0,
        ai_similarity: float = 0.0,
        code_tracing_passed: bool = False
    ) -> Dict[str, Any]:
        """
        Trả về bộ điểm chi tiết 6 miền và cấp độ tổng thể.
        """
        # Phân tích AST tĩnh mã nguồn
        has_functions = False
        func_count = 0
        has_comments = "#" in code_str or "'''" in code_str or '"""' in code_str
        line_count = len([l for l in code_str.splitlines() if l.strip()])

        try:
            tree = ast.parse(code_str)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    func_count += 1
            has_functions = func_count > 0
        except Exception:
            pass

        # D1: Nhận diện & Mô hình hóa Vấn đề (1.0 - 4.0)
        # Dựa trên test pass và sự có mặt của hàm/cấu trúc dữ liệu
        d1 = 1.5
        if test_passed_ratio > 0.5:
            d1 += 1.0
        if test_passed_ratio >= 1.0:
            d1 += 0.8
        if custom_edge_count >= 1:
            d1 += 0.7
        d1 = min(4.0, round(d1, 2))

        # D2: Tư duy Thuật toán & Chiến lược Giải quyết (1.0 - 4.0)
        # Dựa trên thời gian chạy và tính đúng đắn
        d2 = 1.5
        if test_passed_ratio >= 0.8:
            d2 += 1.2
        if execution_time_ms < 50.0 and test_passed_ratio >= 1.0:
            d2 += 1.0
        elif execution_time_ms < 200.0 and test_passed_ratio >= 1.0:
            d2 += 0.6
        d2 = min(4.0, round(d2, 2))

        # D3: Hiện thực hóa Chương trình & Chất lượng Mã nguồn (Clean Code) (1.0 - 4.0)
        d3 = 2.0
        if has_comments:
            d3 += 0.7
        if has_functions and func_count >= 1:
            d3 += 0.8
        if line_count > 5 and line_count < 80:
            d3 += 0.5
        d3 = min(4.0, round(d3, 2))

        # D4: Kiểm thử, Truy vết và Gỡ lỗi (Đặc biệt D4.1 Test biên) (1.0 - 4.0)
        # Trọng tâm bài toán NCS Nguyễn Trọng Nhân
        if custom_edge_count == 0:
            d4 = 1.2  # Mức 1: Novice - Chỉ dựa vào test case mẫu có sẵn
        elif custom_edge_count == 1:
            d4 = 2.2  # Mức 2: Developing - Đã tự tạo 1 test nhưng chưa đủ bao quát
        elif custom_edge_count == 2:
            d4 = 3.2 if edge_passed_ratio >= 0.8 else 2.8  # Mức 3: Proficient - Đáp ứng chuẩn tối thiểu 2 test biên
        else:
            d4 = 3.8 if edge_passed_ratio >= 0.8 else 3.4  # Mức 4: Expert - Vượt chuẩn, bao quát nhiều dạng biên
        d4 = min(4.0, round(d4, 2))

        # D5: Đánh giá & Tối ưu hóa (1.0 - 4.0)
        d5 = 2.0
        if test_passed_ratio >= 1.0 and execution_time_ms < 30.0:
            d5 += 1.5
        elif test_passed_ratio >= 1.0:
            d5 += 0.8
        d5 = min(4.0, round(d5, 2))

        # D6: Sử dụng AI có trách nhiệm (1.0 - 4.0)
        d6 = 3.5
        if ai_similarity > 0.85 and self_edit_ratio < 0.15:
            if code_tracing_passed:
                d6 = 3.0  # Đã chứng minh mức độ hiểu mã qua Mental Execution / Code Tracing
            else:
                d6 = 1.0  # Lệ thuộc AI nghiêm trọng mà không hiểu mã
        elif ai_similarity > 0.6:
            d6 = 2.2
        elif self_edit_ratio >= 0.8:
            d6 = 3.8
        d6 = min(4.0, round(d6, 2))

        domain_scores = {
            "D1": d1,
            "D2": d2,
            "D3": d3,
            "D4": d4,
            "D5": d5,
            "D6": d6
        }

        overall_mean = round(sum(domain_scores.values()) / len(domain_scores), 2)

        if overall_mean >= 3.5:
            tier = "EXPERT"
        elif overall_mean >= 2.8:
            tier = "PROFICIENT"
        elif overall_mean >= 2.0:
            tier = "DEVELOPING"
        else:
            tier = "NOVICE"

        return {
            "domain_scores": domain_scores,
            "overall_mean": overall_mean,
            "overall_tier": tier,
            "edge_test_competency_level": (
                "Level 4 (Expert) - Thiết kế bộ kiểm thử biên chuyên sâu và bao phủ toàn diện"
                if d4 >= 3.5
                else "Level 3 (Proficient) - Đạt chuẩn tối thiểu 2 test biên"
                if d4 >= 3.0
                else "Level 2 (Developing) - Mới tạo 1 test biên, chưa đủ điều kiện công nhận"
                if d4 >= 2.0
                else "Level 1 (Novice) - Hoàn toàn chưa tự thiết kế test biên"
            )
        }
