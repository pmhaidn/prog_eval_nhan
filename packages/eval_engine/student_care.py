# -*- coding: utf-8 -*-
"""
STUDENT CARE BOARD & MICRO CHECK-IN ENGINE
Chắt lọc từ mô hình Affective Check-in & Sổ Quan tâm (adapt-learning),
tùy biến cho bài toán đánh giá năng lực lập trình có AI hỗ trợ (prog_eval_agent).
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from packages.common import config
from .database import CareNote, LearnerCheckin, Submission, User

CHECKIN_MOODS: Dict[int, Dict[str, str]] = {
    4: {"emoji": "😄", "label": "Hứng thú"},
    3: {"emoji": "🙂", "label": "Bình thường"},
    2: {"emoji": "😕", "label": "Bối rối"},
    1: {"emoji": "😩", "label": "Mệt / Nản"},
}

CHECKIN_DIFFICULTIES: Dict[int, str] = {
    1: "Dễ",
    2: "Vừa sức",
    3: "Khó",
}

CARE_LEVELS: Dict[str, Dict[str, str]] = {
    "red": {"label": "Cần quan tâm ngay", "badge": "b-red"},
    "amber": {"label": "Nên theo dõi", "badge": "b-amber"},
    "green": {"label": "Ổn định", "badge": "b-green"},
}

CARE_KINDS: Dict[str, str] = {
    "talk": "Đã hỏi han, động viên trực tiếp",
    "message": "Đã nhắn tin hỗ trợ",
    "meet": "Đã gặp riêng / kèm cặp 1-1",
    "support": "Đã giao bài / gợi ý giàn giáo bổ sung",
    "other": "Ghi chú khác",
}

CARE_TIPS: Dict[str, str] = {
    "frustrated": "Nhắn động viên riêng, gợi ý chia nhỏ bài toán (D1.2) và thử test đơn giản trước để lấy lại tự tin.",
    "confused": "Hướng dẫn lại bước phân tích I/O & điều kiện biên (D1.1) hoặc gợi ý dùng Code Tracing trên mẫu nhỏ.",
    "low_mood": "Sinh viên tự báo cáo mệt/bối rối: hỏi thăm điểm nghẽn cụ thể và mở gợi ý bậc 1 (Conceptual).",
    "ai_dependency": "Cảnh báo lệ thuộc AI (copy-paste cao): yêu cầu sinh viên giải thích từng dòng mã (Mental Execution) trước khi chấm tiếp.",
    "no_edge_cases": "Bài đã qua test chuẩn nhưng chưa tự viết test biên: nhắc sinh viên thử mảng rỗng, số âm hoặc giá trị cực đại.",
    "inactive": "Sinh viên chưa nộp bài hoặc gián đoạn nhiều ngày: nhắn hỏi thăm tiến độ và kiểm tra khó khăn khi dùng IDE.",
    "ok": "Tiến độ ổn định; ghi nhận tích cực để duy trì động lực tự lập trình.",
}

_LEVEL_RANK = {"red": 0, "amber": 1, "green": 2}


def _naive_utc(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=None) if getattr(dt, "tzinfo", None) is not None else dt


def compute_student_care_board(db: Session) -> Dict[str, Any]:
    """Compute prioritized student care list combining telemetry, affect, check-ins, and AI dependency."""
    now = _naive_utc(config.utcnow())
    students: List[User] = (
        db.query(User)
        .filter(User.role == "student", User.is_active == True)  # noqa: E712
        .order_by(User.full_name.asc())
        .all()
    )

    subs = db.query(Submission).order_by(Submission.created_at.desc()).all()
    subs_by_student: Dict[str, List[Submission]] = {}
    for s in subs:
        subs_by_student.setdefault(s.student_id, []).append(s)

    checkins = db.query(LearnerCheckin).order_by(LearnerCheckin.created_at.desc()).all()
    latest_checkin: Dict[str, LearnerCheckin] = {}
    for c in checkins:
        latest_checkin.setdefault(c.student_id, c)

    notes = db.query(CareNote).order_by(CareNote.created_at.desc()).all()
    latest_note: Dict[str, CareNote] = {}
    for n in notes:
        latest_note.setdefault(n.student_id, n)

    authors = {
        u.id: u.full_name
        for u in db.query(User).filter(User.role.in_(("instructor", "admin"))).all()
    }

    summary = {"red": 0, "amber": 0, "green": 0, "cared": 0, "total": len(students)}
    rows: List[Dict[str, Any]] = []

    for st in students:
        st_subs = subs_by_student.get(st.id, [])
        latest_sub: Optional[Submission] = st_subs[0] if st_subs else None
        chk = latest_checkin.get(st.id)
        note = latest_note.get(st.id)

        pts = 0.0
        why: List[str] = []
        issues: Dict[str, float] = {}

        if latest_sub is None:
            pts += 1.5
            why.append("Chưa có bài nộp nào trên hệ thống")
            issues["inactive"] = 1.5
        else:
            aff = latest_sub.affective_state or "ENGAGED_FLOW"
            if aff == "FRUSTRATED_STUCK":
                pts += 3.0
                why.append(f"Cảm xúc hệ thống: Bế tắc ({round(latest_sub.debug_duration_sec or 0)}s)")
                issues["frustrated"] = 3.0
            elif aff == "CONFUSED_STRUGGLING":
                pts += 2.0
                why.append("Cảm xúc hệ thống: Bối rối khi debug")
                issues["confused"] = 2.0

            ai_sim = float(latest_sub.ai_similarity or 0.0)
            if ai_sim > 0.85 and not latest_sub.code_tracing_passed:
                pts += 2.5
                why.append(f"Nguy cơ lệ thuộc AI ({round(ai_sim * 100, 1)}% tương đồng, chưa qua Code Tracing)")
                issues["ai_dependency"] = 2.5

            if (latest_sub.test_cases_passed_ratio or 0.0) >= 1.0 and (latest_sub.custom_edge_tests_created or 0) == 0:
                pts += 1.0
                why.append("Đạt test chuẩn nhưng chưa tự viết test biên")
                issues["no_edge_cases"] = 1.0

            sub_dt = _naive_utc(latest_sub.created_at)
            if sub_dt is not None:
                idle_days = (now - sub_dt).days
                if idle_days >= 3:
                    idle_pts = 3.0 if idle_days >= 10 else (2.0 if idle_days >= 5 else 1.0)
                    pts += idle_pts
                    why.append(f"{idle_days} ngày chưa nộp bài mới")
                    issues["inactive"] = max(issues.get("inactive", 0.0), idle_pts)

        if chk is not None and chk.mood <= 2:
            mood_pts = 2.0 if chk.mood == 1 else 1.5
            pts += mood_pts
            m_info = CHECKIN_MOODS.get(chk.mood, {"emoji": "", "label": ""})
            why.append(f"Tự báo cáo cảm xúc: {m_info['emoji']} {m_info['label']}")
            issues["low_mood"] = mood_pts

        level = "red" if pts >= 4.0 else ("amber" if pts >= 2.0 else "green")
        main_issue = max(issues, key=issues.get) if issues else "ok"

        cared = False
        if note is not None and note.created_at is not None:
            cared = (_naive_utc(now) - _naive_utc(note.created_at)) <= timedelta(days=7)

        summary[level] += 1
        if cared:
            summary["cared"] += 1

        rows.append({
            "student_id": st.id,
            "username": st.username,
            "full_name": st.full_name,
            "submissions_count": len(st_subs),
            "latest_task_id": latest_sub.task_id if latest_sub else None,
            "latest_affective_state": latest_sub.affective_state if latest_sub else None,
            "latest_ai_similarity": round((latest_sub.ai_similarity or 0.0) * 100, 1) if latest_sub else None,
            "latest_checkin": None if chk is None else {
                "mood": chk.mood,
                "mood_label": CHECKIN_MOODS.get(chk.mood, {}).get("label", ""),
                "mood_emoji": CHECKIN_MOODS.get(chk.mood, {}).get("emoji", ""),
                "perceived_difficulty": chk.perceived_difficulty,
                "difficulty_label": CHECKIN_DIFFICULTIES.get(chk.perceived_difficulty, "") if chk.perceived_difficulty else "",
                "note": chk.note or "",
                "created_at": chk.created_at.strftime("%Y-%m-%d %H:%M") if chk.created_at else "",
            },
            "points": round(pts, 1),
            "level": level,
            "level_label": CARE_LEVELS[level]["label"],
            "why": why,
            "main_issue": main_issue,
            "tip": CARE_TIPS.get(main_issue, CARE_TIPS["ok"]),
            "cared": cared,
            "latest_note": None if note is None else {
                "id": note.id,
                "kind": note.kind,
                "kind_label": CARE_KINDS.get(note.kind, note.kind),
                "note": note.note,
                "author_name": authors.get(note.author_id, note.author_id),
                "created_at": note.created_at.strftime("%Y-%m-%d %H:%M") if note.created_at else "",
            },
        })

    rows.sort(key=lambda r: (_LEVEL_RANK[r["level"]], 1 if r["cared"] else 0, -r["points"], r["full_name"]))
    return {"summary": summary, "rows": rows, "care_kinds": CARE_KINDS}
