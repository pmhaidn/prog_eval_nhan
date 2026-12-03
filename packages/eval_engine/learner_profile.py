# -*- coding: utf-8 -*-
"""
6D LEARNER PROFILE & ADAPTIVE TASK ASSIGNMENT (Ported from adapt-learning/app/learner.php)
Tổng hợp mô hình người học 6 chiều và giao/nghiệm thu nhiệm vụ thích ứng.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from packages.common import config
from .behavior_metrics import behavior_profile
from .database import AdaptiveAssignment, LearnerCheckin, LearnerProfile, SkillMastery, Submission
from .skill_mastery import MASTERY_PRIOR

LP_GOALS = {
    "mastery": "Làm chủ tư duy thuật toán & O(n)",
    "teaching": "Nâng cao năng lực sư phạm dạy Tin học",
    "exam": "Hoàn thành xuất sắc học phần",
    "ai_skill": "Ứng dụng AI có trách nhiệm khi lập trình",
}
LP_PACES = {"slow": "Chậm mà chắc", "normal": "Vừa phải", "fast": "Nhanh, thích thử thách"}
LP_STUCK = {"trace": "Tự truy vết biến", "edge": "Thử lại với test nhỏ", "ai": "Hỏi gợi ý Socratic", "ask": "Hỏi giảng viên/bạn bè"}
LP_ACTION_TYPES = {
    "edge_case_drill": "Luyện thiết kế test biên",
    "code_tracing_drill": "Luyện truy vết mã (Code Tracing)",
    "algorithm_practice": "Luyện tập thuật toán trọng tâm",
    "scaffolding_support": "Hỗ trợ giàn giáo 1-1",
}


def save_learner_profile(db: Session, student_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    rec = db.query(LearnerProfile).filter(LearnerProfile.student_id == student_id).first()
    now = config.utcnow()
    if rec is None:
        rec = LearnerProfile(student_id=student_id)
        db.add(rec)

    goal = data.get("goal")
    pace = data.get("pace")
    when_stuck = data.get("when_stuck")
    daily_min = data.get("daily_min")
    motivation = data.get("motivation")

    rec.goal = goal if goal in LP_GOALS else rec.goal
    rec.pace = pace if pace in LP_PACES else rec.pace
    rec.when_stuck = when_stuck if when_stuck in LP_STUCK else rec.when_stuck
    if isinstance(daily_min, int) and 10 <= daily_min <= 240:
        rec.daily_min = daily_min
    if isinstance(motivation, int) and 1 <= motivation <= 5:
        rec.motivation = motivation
    if data.get("note") is not None:
        rec.note = str(data["note"]).strip()[:300] or None
    rec.updated_at = now
    db.commit()
    db.refresh(rec)
    return {
        "student_id": rec.student_id,
        "goal": rec.goal,
        "pace": rec.pace,
        "when_stuck": rec.when_stuck,
        "daily_min": rec.daily_min,
        "motivation": rec.motivation,
        "note": rec.note or "",
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


def get_learner_profile(db: Session, student_id: str) -> Dict[str, Any]:
    rec = db.query(LearnerProfile).filter(LearnerProfile.student_id == student_id).first()
    if rec is None:
        return {"student_id": student_id, "goal": None, "pace": None, "when_stuck": None,
                "daily_min": None, "motivation": None, "note": "", "updated_at": None}
    return {
        "student_id": rec.student_id, "goal": rec.goal, "pace": rec.pace, "when_stuck": rec.when_stuck,
        "daily_min": rec.daily_min, "motivation": rec.motivation, "note": rec.note or "",
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


def _dim_level(score: Optional[float]) -> str:
    if score is None:
        return "Chưa đủ dữ liệu"
    if score >= 75:
        return "Tốt"
    if score >= 55:
        return "Khá"
    if score >= 35:
        return "Cần chú ý"
    return "Đáng lo"


def build_learner_model_6d(db: Session, student_id: str) -> Dict[str, Any]:
    """6-dimension learner model: background, cognition, behavior, motivation, affect, mastery."""
    prof = db.query(LearnerProfile).filter(LearnerProfile.student_id == student_id).first()
    subs = db.query(Submission).filter(Submission.student_id == student_id).order_by(Submission.created_at.desc()).all()
    bh = behavior_profile(db, student_id)
    chks = db.query(LearnerCheckin).filter(LearnerCheckin.student_id == student_id).order_by(LearnerCheckin.created_at.desc()).all()
    skills = db.query(SkillMastery).filter(SkillMastery.student_id == student_id).all()

    # 1. Background / Readiness
    bg_score = 80.0 if (prof and prof.goal and prof.pace) else (50.0 if prof else None)

    # 2. Cognition (Rubric D1-D6 mean scaled 0..100)
    rubric_means: List[float] = []
    for s in subs[:5]:
        try:
            sc = json.loads(s.rubric_scores or "{}")
            vals = [float(v) for v in sc.values() if isinstance(v, (int, float))]
            if vals:
                rubric_means.append(sum(vals) / len(vals))
        except Exception:
            pass
    cog_score = round((sum(rubric_means) / len(rubric_means)) / 4.0 * 100) if rubric_means else None

    # 3. Behavior (IDE metrics average)
    bh_score = bh.get("average_score")

    # 4. Motivation (self-declared 1..5 -> 0..100, or consistency fallback)
    mot_score = round((prof.motivation / 5.0) * 100) if (prof and prof.motivation) else (bh["metrics"]["consistency"]["score"])

    # 5. Affect (latest check-in mood 1..4 -> 0..100, combined with telemetry affect)
    if chks:
        aff_score = round((chks[0].mood / 4.0) * 100)
    elif subs:
        st = subs[0].affective_state or "ENGAGED_FLOW"
        aff_score = 85 if st == "ENGAGED_FLOW" else (50 if st == "CONFUSED_STRUGGLING" else 25)
    else:
        aff_score = None

    # 6. Current Mastery (mean skill mastery_prob * 100)
    mastery_score = (
        round(sum(float(sk.mastery_prob or MASTERY_PRIOR) for sk in skills) / len(skills) * 100)
        if skills else None
    )

    dims = [
        {"key": "background", "name": "Thông tin nền & Mục tiêu", "score": bg_score, "level": _dim_level(bg_score)},
        {"key": "cognition", "name": "Năng lực nhận thức (Rubric D1–D6)", "score": cog_score, "level": _dim_level(cog_score)},
        {"key": "behavior", "name": "Hành vi lập trình trên IDE", "score": bh_score, "level": _dim_level(bh_score)},
        {"key": "motivation", "name": "Động lực & Nhịp độ học tập", "score": mot_score, "level": _dim_level(mot_score)},
        {"key": "affect", "name": "Cảm xúc học tập", "score": aff_score, "level": _dim_level(aff_score)},
        {"key": "mastery", "name": "Thành thạo kỹ năng thuật toán", "score": mastery_score, "level": _dim_level(mastery_score)},
    ]

    needs: List[Dict[str, str]] = []
    if (bh["metrics"]["edge_testing"]["score"] or 100) < 60:
        needs.append({"action_type": "edge_case_drill", "title": "Cần rèn kỹ năng thiết kế test biên", "priority": "high"})
    if (bh["metrics"]["ai_integrity"]["score"] or 100) < 70:
        needs.append({"action_type": "code_tracing_drill", "title": "Cần luyện truy vết mã (Code Tracing) giảm lệ thuộc AI", "priority": "high"})
    if aff_score is not None and aff_score < 55:
        needs.append({"action_type": "scaffolding_support", "title": "Cần hỗ trợ giàn giáo & động viên cảm xúc", "priority": "medium"})
    if mastery_score is not None and mastery_score < 60:
        needs.append({"action_type": "algorithm_practice", "title": "Cần củng cố kỹ năng thuật toán nền tảng", "priority": "medium"})

    assignments = (
        db.query(AdaptiveAssignment)
        .filter(AdaptiveAssignment.student_id == student_id)
        .order_by(AdaptiveAssignment.created_at.desc())
        .limit(10)
        .all()
    )
    return {
        "student_id": student_id,
        "profile": get_learner_profile(db, student_id),
        "dimensions": dims,
        "needs": needs,
        "assignments": [{
            "id": a.id, "task_id": a.task_id, "action_type": a.action_type,
            "action_label": LP_ACTION_TYPES.get(a.action_type, a.action_type),
            "reason": a.reason, "status": a.status,
            "created_at": a.created_at.isoformat() if a.created_at else None,
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        } for a in assignments],
    }


def assign_adaptive_task(
    db: Session,
    teacher_id: str,
    student_id: str,
    *,
    task_id: Optional[str],
    action_type: str,
    reason: str,
) -> Dict[str, Any]:
    atype = action_type if action_type in LP_ACTION_TYPES else "algorithm_practice"
    rec = AdaptiveAssignment(
        student_id=student_id,
        teacher_id=teacher_id,
        task_id=task_id,
        action_type=atype,
        reason=reason.strip(),
        status="pending",
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "student_id": rec.student_id,
        "task_id": rec.task_id,
        "action_type": rec.action_type,
        "action_label": LP_ACTION_TYPES[rec.action_type],
        "reason": rec.reason,
        "status": rec.status,
    }


def refresh_adaptive_assignments(
    db: Session,
    student_id: str,
    *,
    task_id: str,
    passed_standard: bool,
    edge_tests_valid: int,
    tracing_passed: bool,
) -> int:
    """Auto-complete pending assignments when submission evidence satisfies the target."""
    pending = (
        db.query(AdaptiveAssignment)
        .filter(AdaptiveAssignment.student_id == student_id, AdaptiveAssignment.status == "pending")
        .all()
    )
    completed = 0
    now = config.utcnow()
    for a in pending:
        if a.task_id and a.task_id != task_id:
            continue
        ok = False
        if a.action_type == "edge_case_drill" and edge_tests_valid >= 2:
            ok = True
        elif a.action_type == "code_tracing_drill" and tracing_passed:
            ok = True
        elif a.action_type in ("algorithm_practice", "scaffolding_support") and passed_standard:
            ok = True
        if ok:
            a.status = "completed"
            a.completed_at = now
            completed += 1
    if completed:
        db.commit()
    return completed
