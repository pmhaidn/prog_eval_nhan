# -*- coding: utf-8 -*-
"""
RUBRIC EVALUATOR
Đánh giá mức độ năng lực sinh viên Sư phạm Tin học theo Khung chuẩn PROG-COMP-AI-SPTH-2026.
NCS Nguyễn Trọng Nhân

* Nhãn miền D1–D6, mô tả mức độ và ngưỡng xếp loại được đọc từ
  ``tenant_config/rubrics/prog_rubrics.json``.
* Điểm là HEURISTIC tự động (``scoring_method="heuristic_v1"``) dựa trên kết quả sandbox và
  telemetry phía máy chủ; mỗi miền lưu kèm bằng chứng (evidence) để giảng viên thẩm định (HITL).
  Đây chưa phải điểm đã được kiểm định độ tin cậy.
"""

import ast
import json
import os
from pathlib import Path
from typing import Dict, Any, List, Optional

SCORING_METHOD = "heuristic_v1"
RUBRIC_PATH = Path(os.getenv("PROG_EVAL_RUBRIC_PATH") or
                   Path(__file__).resolve().parents[2] / "tenant_config" / "rubrics" / "prog_rubrics.json")

_DEFAULT_LABELS = {
    "D1": "Nhận diện và Mô hình hóa Vấn đề",
    "D2": "Tư duy Thuật toán và Chiến lược Giải quyết",
    "D3": "Hiện thực hóa Chương trình và Chất lượng Mã nguồn",
    "D4": "Kiểm thử, Truy vết và Gỡ lỗi",
    "D5": "Đánh giá, Tối ưu hóa và Phản biện Lời giải",
    "D6": "Sử dụng AI có Trách nhiệm trong Lập trình và Dạy học",
}
_DEFAULT_SCORING = {
    "level_cutoffs": {"level_2_developing": 1.75, "level_3_proficient": 2.5, "level_4_expert": 3.25},
    "overall_tiers": [{"tier": "EXPERT", "min_mean": 3.5}, {"tier": "PROFICIENT", "min_mean": 2.8},
                      {"tier": "DEVELOPING", "min_mean": 2.0}, {"tier": "NOVICE", "min_mean": 0.0}],
}
LEVEL_NAMES = {1: "level_1_novice", 2: "level_2_developing", 3: "level_3_proficient", 4: "level_4_expert"}
LEVEL_LABELS_VI = {1: "Mức 1 – Khởi đầu", 2: "Mức 2 – Đang phát triển", 3: "Mức 3 – Thành thạo", 4: "Mức 4 – Chuyên gia"}


def load_rubric(path: Optional[Path] = None) -> Dict[str, Any]:
    try:
        data = json.loads(Path(path or RUBRIC_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    labels, levels = dict(_DEFAULT_LABELS), {}
    for d in data.get("domains", []):
        did = d.get("domain_id")
        if not did:
            continue
        labels[did] = d.get("domain_name", labels.get(did, did))
        inds = d.get("indicators") or []
        if inds:
            levels[did] = {k: v for k, v in (inds[0].get("rubrics") or {}).items()}
    scoring = {**_DEFAULT_SCORING, **(data.get("scoring") or {})}
    return {"framework_id": data.get("framework_id", "PROG-COMP-AI-SPTH-2026"), "labels": labels,
            "levels": levels, "scoring": scoring}


class RubricEvaluator:
    """Tính toán điểm năng lực đa chiều D1 - D6 dựa trên dữ liệu telemetry và sandbox results."""

    RUBRIC = load_rubric()

    @classmethod
    def domain_labels(cls) -> Dict[str, str]:
        return dict(cls.RUBRIC["labels"])

    @classmethod
    def level_of(cls, score: Optional[float]) -> Optional[int]:
        if score is None:
            return None
        c = cls.RUBRIC["scoring"]["level_cutoffs"]
        if score >= float(c.get("level_4_expert", 3.25)):
            return 4
        if score >= float(c.get("level_3_proficient", 2.5)):
            return 3
        if score >= float(c.get("level_2_developing", 1.75)):
            return 2
        return 1

    @classmethod
    def tier_of(cls, mean: float) -> str:
        tiers = sorted(cls.RUBRIC["scoring"]["overall_tiers"], key=lambda t: -float(t["min_mean"]))
        for t in tiers:
            if mean >= float(t["min_mean"]):
                return t["tier"]
        return tiers[-1]["tier"] if tiers else "NOVICE"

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
        code_tracing_passed: bool = False,
        ai_dependency_flag: Optional[bool] = None,
        pedagogical_explanation: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Trả về điểm chi tiết 6 miền, bằng chứng từng miền và cấp độ tổng thể."""
        code_str = code_str or ""
        func_count = 0
        has_comments = "#" in code_str or "'''" in code_str or '"""' in code_str
        line_count = len([l for l in code_str.splitlines() if l.strip()])
        try:
            tree = ast.parse(code_str)
            func_count = sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
        except Exception:
            pass
        has_functions = func_count > 0
        self_edit = 1.0 if self_edit_ratio is None else float(self_edit_ratio)
        if ai_dependency_flag is None:
            ai_dependency_flag = ai_similarity > 0.85 and self_edit < 0.15

        # D1: Nhận diện & Mô hình hóa Vấn đề
        d1 = 1.5 + (1.0 if test_passed_ratio > 0.5 else 0) + (0.8 if test_passed_ratio >= 1.0 else 0) \
            + (0.7 if custom_edge_count >= 1 else 0)
        d1 = min(4.0, round(d1, 2))

        # D2: Tư duy Thuật toán & Chiến lược Giải quyết (bao gồm diễn giải/mã giả sư phạm)
        expl = (pedagogical_explanation or "").strip()
        expl_len = len(expl)
        expl_bonus = 0.3 if expl_len >= 30 else (0.15 if expl_len >= 10 else 0.0)
        d2 = 1.5 + (1.2 if test_passed_ratio >= 0.8 else 0) + expl_bonus
        if execution_time_ms < 50.0 and test_passed_ratio >= 1.0:
            d2 += 1.0
        elif execution_time_ms < 200.0 and test_passed_ratio >= 1.0:
            d2 += 0.6
        d2 = min(4.0, round(d2, 2))

        # D3: Chất lượng mã nguồn
        d3 = 2.0 + (0.7 if has_comments else 0) + (0.8 if has_functions else 0) + (0.5 if 5 < line_count < 80 else 0)
        d3 = min(4.0, round(d3, 2))

        # D4: Kiểm thử biên (chỉ test biên hợp lệ, phân biệt)
        if custom_edge_count == 0:
            d4 = 1.2
        elif custom_edge_count == 1:
            d4 = 2.2
        elif custom_edge_count == 2:
            d4 = 3.2 if edge_passed_ratio >= 0.8 else 2.8
        else:
            d4 = 3.8 if edge_passed_ratio >= 0.8 else 3.4
        d4 = min(4.0, round(d4, 2))

        # D5: Đánh giá & Tối ưu hóa
        d5 = 2.0
        if test_passed_ratio >= 1.0 and execution_time_ms < 30.0:
            d5 += 1.5
        elif test_passed_ratio >= 1.0:
            d5 += 0.8
        d5 = min(4.0, round(d5, 2))

        # D6: Sử dụng AI có trách nhiệm
        d6 = 3.5
        if ai_dependency_flag:
            d6 = 3.0 if code_tracing_passed else 1.0
        elif ai_similarity > 0.6:
            d6 = 2.2
        elif self_edit >= 0.8:
            d6 = 3.8
        d6 = min(4.0, round(d6, 2))

        domain_scores = {"D1": d1, "D2": d2, "D3": d3, "D4": d4, "D5": d5, "D6": d6}
        evidence = {
            "D1": {"test_passed_ratio": test_passed_ratio, "valid_edge_tests": custom_edge_count},
            "D2": {"test_passed_ratio": test_passed_ratio, "execution_time_ms": execution_time_ms,
                   "has_pedagogical_explanation": expl_len >= 10, "explanation_chars": expl_len},
            "D3": {"has_comments_or_docstring": has_comments, "function_count": func_count,
                   "non_empty_lines": line_count},
            "D4": {"valid_edge_tests": custom_edge_count, "edge_passed_ratio": edge_passed_ratio,
                   "code_tracing_passed": bool(code_tracing_passed)},
            "D5": {"test_passed_ratio": test_passed_ratio, "execution_time_ms": execution_time_ms},
            "D6": {"ai_similarity": ai_similarity, "self_edit_ratio": self_edit_ratio,
                   "ai_dependency_flag": bool(ai_dependency_flag), "code_tracing_passed": bool(code_tracing_passed)},
        }
        overall_mean = round(sum(domain_scores.values()) / len(domain_scores), 2)
        tier = cls.tier_of(overall_mean)
        levels = {k: cls.level_of(v) for k, v in domain_scores.items()}

        return {
            "domain_scores": domain_scores,
            "domain_levels": levels,
            "domain_labels": cls.domain_labels(),
            "evidence": evidence,
            "scoring_method": SCORING_METHOD,
            "framework_id": cls.RUBRIC["framework_id"],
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
            ),
        }
