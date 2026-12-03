# -*- coding: utf-8 -*-
"""
EDGE CASE ANALYZER
Phân tích chất lượng các bộ kiểm thử biên (Custom Edge Tests) do sinh viên tự xây dựng.
Kiểm tra tính hợp lệ, phân loại dạng biên (mảng rỗng, cực trị, số âm, trùng lặp...)
và tính toán chỉ số custom_edge_tests_created.

NCS Nguyễn Trọng Nhân - Luận án Tiến sĩ Sư phạm Tin học
"""

import json
from typing import Dict, Any, List, Tuple


def _canon(x: Any) -> str:
    try:
        return json.dumps(x, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        return repr(x)


class EdgeCaseAnalyzer:
    """
    Phân tích và thẩm định các test case biên do sinh viên tự tạo.
    """

    EDGE_TYPES = {
        "EMPTY_CONTAINER": "Tập dữ liệu rỗng (mảng rỗng [], chuỗi rỗng \"\")",
        "SINGLE_ELEMENT": "Tập dữ liệu chỉ có 1 phần tử đơn lẻ",
        "NEGATIVE_VALUES": "Giá trị số âm hoặc biên âm cực đại",
        "ZERO_VALUES": "Phần tử giá trị 0",
        "EXTREME_VALUES": "Giá trị cực trị lớn vượt ngưỡng thông thường",
        "DUPLICATE_ELEMENTS": "Các phần tử trùng lặp hoặc mảng toàn bộ giá trị giống nhau",
        "NOT_FOUND_TARGET": "Trường hợp giá trị tìm kiếm không tồn tại trong cấu trúc",
        "ALREADY_SORTED_REVERSED": "Dữ liệu đã sắp xếp ngược hoặc xoay hết vòng"
    }

    @classmethod
    def classify_edge_case(cls, input_args: Any) -> List[str]:
        """
        Nhận diện các đặc tính biên trong tham số đầu vào.
        """
        detected = []

        def inspect_value(val):
            if val == [] or val == "" or val == {} or val == ():
                detected.append("EMPTY_CONTAINER")
            elif isinstance(val, (list, tuple)) and len(val) == 1:
                detected.append("SINGLE_ELEMENT")
            elif isinstance(val, (int, float)):
                if val < 0:
                    detected.append("NEGATIVE_VALUES")
                elif val == 0:
                    detected.append("ZERO_VALUES")
                elif abs(val) >= 1000000:
                    detected.append("EXTREME_VALUES")
            elif isinstance(val, list):
                if any(isinstance(x, (int, float)) and x < 0 for x in val):
                    detected.append("NEGATIVE_VALUES")
                # Phần tử có thể là list/dict lồng nhau (không hash được) -> so sánh qua JSON chuẩn hoá
                if len(val) > 1 and len({_canon(x) for x in val}) == 1:
                    detected.append("DUPLICATE_ELEMENTS")
                if len(val) >= 1000:
                    detected.append("EXTREME_VALUES")

        if isinstance(input_args, list):
            for item in input_args:
                inspect_value(item)
        elif isinstance(input_args, dict):
            for k, item in input_args.items():
                inspect_value(item)
        else:
            inspect_value(input_args)

        return list(set(detected))

    @classmethod
    def analyze_submission_edge_cases(
        cls,
        custom_tests: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Thẩm định toàn diện danh sách test biên sinh viên nộp.
        """
        count = len(custom_tests)
        categories_covered = set()
        validated_tests = []

        for idx, tc in enumerate(custom_tests):
            inp = tc.get("input_args", tc.get("inputs"))
            exp = tc.get("expected_output", tc.get("expected"))
            desc = tc.get("edge_description", "")

            # Phân loại biên
            detected_types = cls.classify_edge_case(inp)
            for t in detected_types:
                categories_covered.add(t)

            validated_tests.append({
                "index": idx + 1,
                "input_args": inp,
                "expected_output": exp,
                "edge_description": desc or ", ".join([cls.EDGE_TYPES.get(t, t) for t in detected_types]) or "Test case biên do sinh viên tự định nghĩa",
                "detected_types": detected_types,
                "is_genuine_edge": len(detected_types) > 0 or bool(desc)
            })

        has_sufficient_edges = count >= 2
        coverage_ratio = len(categories_covered) / max(len(cls.EDGE_TYPES), 1)

        return {
            "custom_edge_tests_created": count,
            "has_sufficient_edges": has_sufficient_edges,
            "categories_covered": list(categories_covered),
            "category_count": len(categories_covered),
            "coverage_ratio": round(coverage_ratio, 3),
            "validated_tests": validated_tests,
            "feedback": (
                "Sinh viên đã thiết kế đủ số lượng test biên tối thiểu (>= 2)."
                if has_sufficient_edges
                else f"Sinh viên mới thiết kế {count}/2 test biên tối thiểu. Cần bổ sung thêm."
            )
        }
