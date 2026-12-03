# -*- coding: utf-8 -*-
"""
CLASS & EXPERIMENT GROUP REPORT (Ported from adapt-learning/app/class_report.php)
Tổng hợp kết quả thực nghiệm theo học phần và nhóm TN/ĐC cho Cổng Giảng viên HITL.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from .database import RM, Submission, User


def report_rank(score_4: Optional[float]) -> Dict[str, str]:
    if score_4 is None:
        return {"label": "Chưa xếp loại", "tone": "muted"}
    if score_4 >= 3.5:
        return {"label": "Xuất sắc", "tone": "good"}
    if score_4 >= 3.0:
        return {"label": "Giỏi", "tone": "good"}
    if score_4 >= 2.5:
        return {"label": "Khá", "tone": "ok"}
    if score_4 >= 1.75:
        return {"label": "Trung bình", "tone": "warn"}
    return {"label": "Cần hỗ trợ", "tone": "bad"}


def report_comment(r: Dict[str, Any]) -> str:
    if r["submissions_count"] == 0:
        return "Chưa có bài nộp nào trong phạm vi lọc."
    parts = [
        f"Nộp {r['submissions_count']} lượt ({r['tasks_passed']} bài đạt 100% test chuẩn)",
        f"TB {r['avg_edge_tests']:.1f} test biên/lượt",
    ]
    if r["avg_rubric_score"] is not None:
        parts.append(f"Rubric TB {r['avg_rubric_score']:.2f}/4.0 ({r['rank']['label']})")
    if r["ai_dependency_count"] > 0:
        parts.append(f"{r['ai_dependency_count']} cảnh báo AI (Code Tracing đạt: {r['tracing_passed_count']})")
    return "; ".join(parts) + "."


def _group_stats(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not rows:
        return {
            "students_count": 0, "submissions_count": 0,
            "avg_rubric_score": None, "avg_tests_passed_ratio": None,
            "avg_edge_tests": None, "ai_dependency_count": 0, "tracing_passed_count": 0,
        }
    r_scores = [r["avg_rubric_score"] for r in rows if r["avg_rubric_score"] is not None]
    t_ratios = [r["avg_tests_passed_ratio"] for r in rows if r["avg_tests_passed_ratio"] is not None]
    e_avgs = [r["avg_edge_tests"] for r in rows if r["submissions_count"] > 0]
    return {
        "students_count": len(rows),
        "submissions_count": sum(r["submissions_count"] for r in rows),
        "avg_rubric_score": round(sum(r_scores) / len(r_scores), 2) if r_scores else None,
        "avg_tests_passed_ratio": round(sum(t_ratios) / len(t_ratios), 3) if t_ratios else None,
        "avg_edge_tests": round(sum(e_avgs) / len(e_avgs), 2) if e_avgs else None,
        "ai_dependency_count": sum(r["ai_dependency_count"] for r in rows),
        "tracing_passed_count": sum(r["tracing_passed_count"] for r in rows),
    }


def class_report_data(
    db: Session,
    *,
    course_id: Optional[int] = None,
    study_group: Optional[str] = None,
) -> Dict[str, Any]:
    students = (
        db.query(User)
        .filter(User.role == "student", User.is_active == True)  # noqa: E712
        .order_by(User.full_name.asc())
        .all()
    )
    enroll_q = db.query(RM.StudyEnrollment)
    if course_id is not None:
        enroll_q = enroll_q.filter(RM.StudyEnrollment.course_id == course_id)
    enrollments = enroll_q.all()
    enroll_map: Dict[str, Any] = {}
    for e in enrollments:
        enroll_map[e.user_id] = e

    subs = db.query(Submission).order_by(Submission.created_at.desc()).all()
    subs_by_student: Dict[str, List[Submission]] = {}
    for s in subs:
        if course_id is not None and s.course_id != course_id:
            continue
        subs_by_student.setdefault(s.student_id, []).append(s)

    want_group = study_group.upper() if study_group else None
    rows: List[Dict[str, Any]] = []

    for st in students:
        enr = enroll_map.get(st.id)
        if course_id is not None and enr is None and st.id not in subs_by_student:
            continue
        grp = (enr.study_group if enr else None) or (subs_by_student.get(st.id, [None])[0].study_group if subs_by_student.get(st.id) else None)
        if want_group and (grp or "") != want_group:
            continue

        st_subs = subs_by_student.get(st.id, [])
        rubric_vals: List[float] = []
        passed_tasks = set()
        ai_dep_cnt = 0
        tracing_cnt = 0

        for s in st_subs:
            if (s.test_cases_passed_ratio or 0.0) >= 1.0:
                passed_tasks.add(s.task_id)
            if (s.ai_similarity or 0.0) > 0.85:
                ai_dep_cnt += 1
            if s.code_tracing_passed:
                tracing_cnt += 1
            try:
                sc = json.loads(s.rubric_scores or "{}")
                vals = [float(v) for v in sc.values() if isinstance(v, (int, float))]
                if vals:
                    rubric_vals.append(sum(vals) / len(vals))
            except Exception:
                pass

        avg_rubric = round(sum(rubric_vals) / len(rubric_vals), 2) if rubric_vals else None
        avg_pass = round(sum(float(s.test_cases_passed_ratio or 0.0) for s in st_subs) / len(st_subs), 3) if st_subs else None
        avg_edges = round(sum(int(s.custom_edge_tests_created or 0) for s in st_subs) / len(st_subs), 2) if st_subs else 0.0
        rank = report_rank(avg_rubric)

        row = {
            "student_id": st.id,
            "username": st.username,
            "full_name": st.full_name,
            "study_group": grp or "UNASSIGNED",
            "submissions_count": len(st_subs),
            "tasks_passed": len(passed_tasks),
            "avg_tests_passed_ratio": avg_pass,
            "avg_edge_tests": avg_edges,
            "avg_rubric_score": avg_rubric,
            "ai_dependency_count": ai_dep_cnt,
            "tracing_passed_count": tracing_cnt,
            "rank": rank,
        }
        row["comment"] = report_comment(row)
        rows.append(row)

    exp_rows = [r for r in rows if r["study_group"] == "EXPERIMENTAL"]
    ctrl_rows = [r for r in rows if r["study_group"] == "CONTROL"]
    return {
        "course_id": course_id,
        "study_group": want_group,
        "summary": {
            "all": _group_stats(rows),
            "experimental": _group_stats(exp_rows),
            "control": _group_stats(ctrl_rows),
        },
        "rows": rows,
    }
