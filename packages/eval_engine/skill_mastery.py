# -*- coding: utf-8 -*-
"""
SKILL MASTERY & LEITNER SPACED REPETITION (Ported from adapt-learning/app/mastery.php & drill.php)
Theo dõi mức thành thạo theo chủ đề thuật toán và lịch ôn tập ngắt quãng 6 hộp Leitner.
"""
from __future__ import annotations

import re
from datetime import timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from packages.common import config
from .database import ProgrammingTask, SkillMastery

REVIEW_DAYS: List[int] = [0, 1, 3, 7, 14, 30]
MASTERY_PRIOR: float = 0.35


def _naive_utc(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=None) if getattr(dt, "tzinfo", None) is not None else dt


def skill_norm(name: str) -> str:
    s = re.sub(r"^\s*(Chương|Chủ đề|Bài|Phần|Unit)\s+[IVXLC\d]+\s*[.:\-–]?\s*", "", name or "", flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    return (s or (name or "").strip() or "Algorithm")[:120]


def skill_key(name: str) -> str:
    norm = skill_norm(name).lower()
    return re.sub(r"[^\w]+", " ", norm).strip()[:120]


def update_skill_mastery(
    db: Session,
    student_id: str,
    skill_name: str,
    *,
    passed_standard: bool,
    edge_tests_valid: int,
    ai_dep_triggered: bool = False,
    tracing_passed: bool = False,
) -> Dict[str, Any]:
    """Update student's algorithmic skill mastery & Leitner box after a submission."""
    norm_name = skill_norm(skill_name)
    key = skill_key(norm_name)
    now = _naive_utc(config.utcnow())

    rec = (
        db.query(SkillMastery)
        .filter(SkillMastery.student_id == student_id, SkillMastery.skill_key == key)
        .first()
    )
    if rec is None:
        rec = SkillMastery(
            student_id=student_id,
            skill_key=key,
            skill_name=norm_name,
            mastery_prob=MASTERY_PRIOR,
            leitner_box=0,
            attempts_count=0,
            mastered_count=0,
        )
        db.add(rec)

    rec.attempts_count = int(rec.attempts_count or 0) + 1
    mastered = bool(passed_standard and edge_tests_valid >= 2 and (not ai_dep_triggered or tracing_passed))

    p = float(rec.mastery_prob if rec.mastery_prob is not None else MASTERY_PRIOR)
    box = int(rec.leitner_box or 0)
    if mastered:
        p = round(min(0.99, p + 0.30 * (1.0 - p)), 3)
        box = min(5, box + 1)
        rec.mastered_count = int(rec.mastered_count or 0) + 1
    else:
        p = round(max(0.05, p * 0.78), 3)
        box = max(0, box - 1)

    rec.mastery_prob = p
    rec.leitner_box = box
    rec.last_practiced_at = now
    rec.next_review_at = now + timedelta(days=REVIEW_DAYS[box])
    db.commit()
    db.refresh(rec)

    return {
        "skill_key": rec.skill_key,
        "skill_name": rec.skill_name,
        "mastery_prob": rec.mastery_prob,
        "leitner_box": rec.leitner_box,
        "mastered": mastered,
        "next_review_at": rec.next_review_at.isoformat() if rec.next_review_at else None,
    }


def skills_progress(db: Session, student_id: str) -> Dict[str, Any]:
    now = _naive_utc(config.utcnow())
    recs = (
        db.query(SkillMastery)
        .filter(SkillMastery.student_id == student_id)
        .order_by(SkillMastery.mastery_prob.asc())
        .all()
    )
    items: List[Dict[str, Any]] = []
    due_reviews: List[Dict[str, Any]] = []
    for r in recs:
        due = r.next_review_at is not None and _naive_utc(r.next_review_at) <= now
        row = {
            "skill_key": r.skill_key,
            "skill_name": r.skill_name,
            "mastery_prob": round(float(r.mastery_prob or MASTERY_PRIOR), 3),
            "leitner_box": int(r.leitner_box or 0),
            "attempts_count": int(r.attempts_count or 0),
            "mastered_count": int(r.mastered_count or 0),
            "due_for_review": due,
            "next_review_at": r.next_review_at.isoformat() if r.next_review_at else None,
        }
        items.append(row)
        if due:
            due_reviews.append(row)

    tasks = db.query(ProgrammingTask).all()
    recommended_task = None
    if tasks:
        target_skill = (due_reviews[0]["skill_key"] if due_reviews else (items[0]["skill_key"] if items else None))
        if target_skill:
            for t in tasks:
                if skill_key(t.category or "Algorithm") == target_skill:
                    recommended_task = {"id": t.id, "title": t.title, "category": t.category, "difficulty": t.difficulty}
                    break
        if recommended_task is None:
            t0 = tasks[0]
            recommended_task = {"id": t0.id, "title": t0.title, "category": t0.category, "difficulty": t0.difficulty}

    return {
        "student_id": student_id,
        "skills": items,
        "due_reviews_count": len(due_reviews),
        "due_reviews": due_reviews,
        "recommended_task": recommended_task,
    }
