# -*- coding: utf-8 -*-
"""
PROGRAMMING BEHAVIOR METRICS (Ported & Adapted from adapt-learning/app/behavior.php)
Tính hồ sơ hành vi lập trình 6 chỉ số (thang 0..100) từ dữ liệu thật trên IDE:
  1. self_reliance     – Tính chủ động tự lập trình (tỷ lệ tự gõ)
  2. edge_testing      – Thói quen kiểm thử biên (Edge Case Testing)
  3. debug_persistence – Độ bền bỉ gỡ lỗi & hoàn thiện bài
  4. ai_integrity      – Sử dụng AI có trách nhiệm (không lệ thuộc copy-paste)
  5. consistency       – Tần suất luyện tập đều đặn
  6. reflection        – Tự phản chiếu cảm xúc & độ khó (Micro Check-in)
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from packages.common import config
from .database import LearnerCheckin, RunLog, Submission

BEHAVIOR_LABELS: Dict[str, str] = {
    "self_reliance": "Tính chủ động tự code",
    "edge_testing": "Thói quen kiểm thử biên",
    "debug_persistence": "Độ bền bỉ gỡ lỗi",
    "ai_integrity": "Sử dụng AI lành mạnh",
    "consistency": "Đều đặn luyện tập",
    "reflection": "Tự phản chiếu (Check-in)",
}


def _naive_utc(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=None) if getattr(dt, "tzinfo", None) is not None else dt


def bh_level(score: Optional[float]) -> Dict[str, str]:
    if score is None:
        return {"label": "Chưa đủ dữ liệu", "tone": "muted"}
    if score >= 75:
        return {"label": "Tốt", "tone": "good"}
    if score >= 55:
        return {"label": "Khá", "tone": "ok"}
    if score >= 35:
        return {"label": "Cần chú ý", "tone": "warn"}
    return {"label": "Đáng lo", "tone": "bad"}


def bh_advice(key: str, score: Optional[float]) -> str:
    if score is None:
        return "Chưa có đủ dữ liệu quan sát trong khoảng thời gian này."
    if score >= 75:
        return {
            "self_reliance": "Tự viết mã nguồn tốt, ít phụ thuộc dán đoạn mã dài.",
            "edge_testing": "Thiết kế test biên đầy đủ, chủ động kiểm tra trường hợp đặc biệt.",
            "debug_persistence": "Kiên trì sửa lỗi và hoàn thiện bài nộp đạt chuẩn.",
            "ai_integrity": "Tương tác AI lành mạnh, hiểu và làm chủ mã nguồn.",
            "consistency": "Duy trì nhịp độ luyện tập lập trình đều đặn.",
            "reflection": "Thường xuyên tự phản chiếu cảm xúc và độ khó sau khi nộp bài.",
        }.get(key, "Duy trì phong độ tốt.")
    return {
        "self_reliance": "Tăng tỷ lệ tự gõ và chỉnh sửa mã nguồn thay vì dán nguyên khối từ nguồn ngoài.",
        "edge_testing": "Tập thói quen tự viết tối thiểu 2 test biên (mảng rỗng, số âm, cực trị) trước khi nộp.",
        "debug_persistence": "Khi gặp lỗi, chia nhỏ bài toán và chạy thử từng hàm con thay vì dừng sớm.",
        "ai_integrity": "Hạn chế sao chép nguyên văn câu trả lời AI; luyện tập giải thích từng dòng mã (Code Tracing).",
        "consistency": "Nên duy trì luyện tập đều đặn nhiều ngày trong tuần thay vì dồn một lúc.",
        "reflection": "Gửi cảm nhận nhanh (Check-in) sau mỗi lượt nộp để giảng viên hỗ trợ kịp thời.",
    }.get(key, "Cần cải thiện thêm ở chỉ số này.")


def behavior_avg(metrics: Dict[str, Dict[str, Any]]) -> Optional[int]:
    vals = [m["score"] for m in metrics.values() if isinstance(m.get("score"), (int, float))]
    if not vals:
        return None
    return int(round(sum(vals) / len(vals)))


def behavior_profile(db: Session, student_id: str, days: int = 30) -> Dict[str, Any]:
    now = _naive_utc(config.utcnow())
    since = now - timedelta(days=days)

    subs: List[Submission] = [
        s for s in db.query(Submission).filter(Submission.student_id == student_id).order_by(Submission.created_at.desc()).all()
        if s.created_at is None or _naive_utc(s.created_at) >= since
    ]
    runs: List[RunLog] = [
        r for r in db.query(RunLog).filter(RunLog.student_id == student_id).all()
        if r.created_at is None or _naive_utc(r.created_at) >= since
    ]
    checkins: List[LearnerCheckin] = [
        c for c in db.query(LearnerCheckin).filter(LearnerCheckin.student_id == student_id).all()
        if c.created_at is None or _naive_utc(c.created_at) >= since
    ]

    metrics: Dict[str, Dict[str, Any]] = {}

    # 1. Self reliance (typed ratio)
    se_vals = [float(s.student_self_edit_ratio) for s in subs if s.student_self_edit_ratio is not None]
    se_score = round(sum(se_vals) / len(se_vals) * 100) if se_vals else None
    metrics["self_reliance"] = {
        "name": BEHAVIOR_LABELS["self_reliance"],
        "score": se_score,
        "value": f"{se_score}%" if se_score is not None else "—",
        "level": bh_level(se_score),
        "advice": bh_advice("self_reliance", se_score),
    }

    # 2. Edge testing (avg valid custom edge tests; >=2 => 100)
    if subs:
        avg_edges = sum(int(s.custom_edge_tests_created or 0) for s in subs) / len(subs)
        edge_score = min(100, int(round((avg_edges / 2.0) * 100)))
        edge_val = f"{avg_edges:.1f} test/lượt"
    else:
        edge_score = None
        edge_val = "—"
    metrics["edge_testing"] = {
        "name": BEHAVIOR_LABELS["edge_testing"],
        "score": edge_score,
        "value": edge_val,
        "level": bh_level(edge_score),
        "advice": bh_advice("edge_testing", edge_score),
    }

    # 3. Debug persistence (pass rate across submissions + recovery after failed runs)
    if subs:
        passed_cnt = sum(1 for s in subs if (s.test_cases_passed_ratio or 0.0) >= 1.0)
        dbg_score = int(round((passed_cnt / len(subs)) * 100))
        dbg_val = f"{passed_cnt}/{len(subs)} lượt đạt"
    else:
        dbg_score = None
        dbg_val = "—"
    metrics["debug_persistence"] = {
        "name": BEHAVIOR_LABELS["debug_persistence"],
        "score": dbg_score,
        "value": dbg_val,
        "level": bh_level(dbg_score),
        "advice": bh_advice("debug_persistence", dbg_score),
    }

    # 4. AI integrity (100 - avg ai_similarity*100, boosted if tracing passed)
    if subs:
        healthy = 0
        for s in subs:
            sim = float(s.ai_similarity or 0.0)
            if sim <= 0.85 or s.code_tracing_passed:
                healthy += 1
        ai_score = int(round((healthy / len(subs)) * 100))
        avg_sim = sum(float(s.ai_similarity or 0.0) for s in subs) / len(subs)
        ai_val = f"{avg_sim * 100:.0f}% tương đồng AI"
    else:
        ai_score = None
        ai_val = "—"
    metrics["ai_integrity"] = {
        "name": BEHAVIOR_LABELS["ai_integrity"],
        "score": ai_score,
        "value": ai_val,
        "level": bh_level(ai_score),
        "advice": bh_advice("ai_integrity", ai_score),
    }

    # 5. Consistency (active days in window; >=6 days => 100)
    active_dates = set()
    for item in (*subs, *runs, *checkins):
        if item.created_at is not None:
            active_dates.add(_naive_utc(item.created_at).date())
    if active_dates or subs or runs:
        days_cnt = max(len(active_dates), 1 if (subs or runs) else 0)
        cons_score = min(100, int(round((days_cnt / 6.0) * 100)))
        cons_val = f"{days_cnt} ngày hoạt động"
    else:
        cons_score = None
        cons_val = "—"
    metrics["consistency"] = {
        "name": BEHAVIOR_LABELS["consistency"],
        "score": cons_score,
        "value": cons_val,
        "level": bh_level(cons_score),
        "advice": bh_advice("consistency", cons_score),
    }

    # 6. Reflection (check-ins vs submissions)
    if subs or checkins:
        ref_ratio = min(1.0, len(checkins) / max(len(subs), 1))
        ref_score = int(round(ref_ratio * 100))
        ref_val = f"{len(checkins)} check-in"
    else:
        ref_score = None
        ref_val = "—"
    metrics["reflection"] = {
        "name": BEHAVIOR_LABELS["reflection"],
        "score": ref_score,
        "value": ref_val,
        "level": bh_level(ref_score),
        "advice": bh_advice("reflection", ref_score),
    }

    avg = behavior_avg(metrics)
    return {
        "student_id": student_id,
        "window_days": days,
        "submissions_count": len(subs),
        "runs_count": len(runs),
        "checkins_count": len(checkins),
        "active_days": len(active_dates),
        "average_score": avg,
        "overall_level": bh_level(avg),
        "metrics": metrics,
    }
