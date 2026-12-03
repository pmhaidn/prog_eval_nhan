# -*- coding: utf-8 -*-
"""
KHẢO SÁT THỰC NGHIỆM 3 ĐỢT (T0–T1–T2) & CẢNH BÁO CHÉO
Port & tùy biến từ adapt-learning/app/survey.php cho đề tài Đánh giá Năng lực Lập trình với AI Tác tử (prog_eval_nhan).
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from packages.common import config
from .behavior_metrics import behavior_profile
from .database import SurveyResponse

SV_WAVES: Dict[str, Dict[str, Any]] = {
    "T0": {
        "name": "Đợt 1 · Đầu thực nghiệm",
        "desc": "Tự hiệu quả lập trình, thói quen kiểm thử biên, nhận thức về lệ thuộc AI",
        "constructs": ["PSE", "ECT", "AIA"],
    },
    "T1": {
        "name": "Đợt 2 · Giữa thực nghiệm",
        "desc": "Tự điều chỉnh khi gỡ lỗi, cảm xúc tích cực và tiêu cực khi lập trình",
        "constructs": ["SRL", "CXTC", "CXTIC"],
    },
    "T2": {
        "name": "Đợt 3 · Cuối thực nghiệm",
        "desc": "Giá trị sư phạm của Code Tracing & Socratic, kỳ vọng hiệu quả, ý định sử dụng",
        "constructs": ["PED", "KVHQ", "YDSD"],
    },
}

SV_CONSTRUCTS: Dict[str, Dict[str, Any]] = {
    "PSE": {"name": "Tự hiệu quả lập trình (Programming Self-Efficacy)", "high_good": True},
    "ECT": {"name": "Thói quen kiểm thử biên (Edge Case Habit)", "high_good": True},
    "AIA": {"name": "Nhận thức chống lệ thuộc AI (AI Autonomy)", "high_good": True},
    "SRL": {"name": "Tự điều chỉnh khi gỡ lỗi (Debug Self-Regulation)", "high_good": True},
    "CXTC": {"name": "Cảm xúc tích cực khi lập trình", "high_good": True},
    "CXTIC": {"name": "Cảm xúc tiêu cực / lo âu khi lập trình", "high_good": False},
    "PED": {"name": "Giá trị sư phạm Code Tracing & Socratic", "high_good": True},
    "KVHQ": {"name": "Kỳ vọng hiệu quả hệ thống (Performance Expectancy)", "high_good": True},
    "YDSD": {"name": "Ý định sử dụng lâu dài (Behavioral Intention)", "high_good": True},
}

SV_ITEMS: List[Dict[str, Any]] = [
    # T0
    {"code": "PSE1", "wave": "T0", "con": "PSE", "rev": False, "text": "Tôi tự tin có thể tự phân tích yêu cầu và thiết kế thuật toán cho bài toán lập trình mới."},
    {"code": "PSE2", "wave": "T0", "con": "PSE", "rev": False, "text": "Tôi có thể tự viết mã Python hoàn chỉnh mà không cần sao chép lời giải có sẵn."},
    {"code": "ECT1", "wave": "T0", "con": "ECT", "rev": False, "text": "Tôi thường chủ động kiểm tra các trường hợp biên (mảng rỗng, số âm, cực trị) trước khi nộp bài."},
    {"code": "ECT2", "wave": "T0", "con": "ECT", "rev": True, "text": "Tôi thường chỉ chạy thử các ví dụ đề bài cho sẵn, hiếm khi tự nghĩ thêm test case."},
    {"code": "AIA1", "wave": "T0", "con": "AIA", "rev": False, "text": "Khi dùng AI gợi ý, tôi luôn kiểm tra lại logic và tự giải thích được từng dòng lệnh."},
    {"code": "AIA2", "wave": "T0", "con": "AIA", "rev": True, "text": "Tôi thường sao chép nguyên đoạn mã từ AI mà chưa hiểu rõ cách hoạt động bên trong."},
    # T1
    {"code": "SRL1", "wave": "T1", "con": "SRL", "rev": False, "text": "Khi gặp lỗi sai test ẩn, tôi tự truy vết giá trị biến để tìm nguyên nhân gốc rễ."},
    {"code": "SRL2", "wave": "T1", "con": "SRL", "rev": False, "text": "Tôi biết cách chia nhỏ bài toán phức tạp thành các hàm/bước xử lý độc lập."},
    {"code": "CXTC1", "wave": "T1", "con": "CXTC", "rev": False, "text": "Tôi cảm thấy hứng thú khi tự mình vượt qua được các test biên khó."},
    {"code": "CXTIC1", "wave": "T1", "con": "CXTIC", "rev": False, "text": "Tôi cảm thấy căng thẳng hoặc bế tắc khi gỡ lỗi kéo dài trên IDE."},
    {"code": "CXTIC2", "wave": "T1", "con": "CXTIC", "rev": False, "text": "Tôi lo ngại việc mình không giải quyết được bài toán nếu không có AI viết hộ code."},
    # T2
    {"code": "PED1", "wave": "T2", "con": "PED", "rev": False, "text": "Thử thách Code Tracing (Mental Execution) giúp tôi hiểu sâu bản chất thuật toán hơn."},
    {"code": "PED2", "wave": "T2", "con": "PED", "rev": False, "text": "Gợi ý Socratic từng bước của hệ thống hữu ích cho việc học và dạy Tin học của tôi."},
    {"code": "KVHQ1", "wave": "T2", "con": "KVHQ", "rev": False, "text": "Hệ thống giúp tôi cải thiện rõ rệt năng lực kiểm thử biên và tối ưu thuật toán."},
    {"code": "YDSD1", "wave": "T2", "con": "YDSD", "rev": False, "text": "Tôi sẵn sàng tiếp tục sử dụng hệ thống này trong học tập và thực hành sư phạm."},
]

ALL_CONSTRUCT_CODES = list(SV_CONSTRUCTS.keys())


def sv_items(wave: str) -> List[Dict[str, Any]]:
    return [it for it in SV_ITEMS if it["wave"] == wave]


def sv_scores(answers: Dict[str, Any]) -> Dict[str, float]:
    """Compute construct means on 1..5 scale (reverse-scored where rev=True; 0=N/A ignored)."""
    acc: Dict[str, List[int]] = {}
    for it in SV_ITEMS:
        raw = answers.get(it["code"])
        if raw is None:
            continue
        try:
            v = int(raw)
        except (TypeError, ValueError):
            continue
        if v < 1 or v > 5:
            continue
        if it["rev"]:
            v = 6 - v
        acc.setdefault(it["con"], []).append(v)
    return {c: round(sum(vs) / len(vs), 2) for c, vs in acc.items() if vs}


def sv_band(val: float, high_good: bool = True) -> Dict[str, str]:
    x = val if high_good else (6.0 - val)
    if x >= 4.0:
        return {"label": "Tốt", "tone": "good"}
    if x >= 3.0:
        return {"label": "Khá", "tone": "ok"}
    if x >= 2.5:
        return {"label": "Cần chú ý", "tone": "warn"}
    return {"label": "Đáng lo", "tone": "bad"}


def sv_alerts(scores: Dict[str, float], bh: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
    """Cross-check self-reported construct scores against real IDE telemetry behavior."""
    alerts: List[Dict[str, str]] = []
    metrics = (bh or {}).get("metrics") or {}

    aia = scores.get("AIA")
    ai_int = (metrics.get("ai_integrity") or {}).get("score")
    if aia is not None and ai_int is not None and aia >= 3.8 and ai_int < 60:
        alerts.append({
            "code": "MISMATCH_AI_AUTONOMY",
            "severity": "high",
            "message": f"Tự đánh giá tự chủ AI cao ({aia}/5) nhưng hành vi IDE ghi nhận chỉ số AI lành mạnh thấp ({ai_int}/100).",
        })

    ect = scores.get("ECT")
    edge_sc = (metrics.get("edge_testing") or {}).get("score")
    if ect is not None and edge_sc is not None and ect >= 3.5 and edge_sc < 50:
        alerts.append({
            "code": "MISMATCH_EDGE_TESTING",
            "severity": "medium",
            "message": f"Tự nhận thói quen test biên tốt ({ect}/5) nhưng thực tế nộp bài còn thiếu test biên ({edge_sc}/100).",
        })

    cxtic = scores.get("CXTIC")
    if cxtic is not None and cxtic >= 3.5:
        alerts.append({
            "code": "HIGH_NEGATIVE_AFFECT",
            "severity": "medium",
            "message": f"Cảm xúc tiêu cực khi lập trình ở mức cao ({cxtic}/5); cần hỗ trợ giàn giáo bậc 1.",
        })

    return alerts


def save_survey_response(db: Session, student_id: str, wave: str, answers: Dict[str, Any], submit: bool = True) -> Dict[str, Any]:
    if wave not in SV_WAVES:
        raise ValueError(f"Đợt khảo sát không hợp lệ: {wave}")

    valid_codes = {it["code"] for it in sv_items(wave)}
    cleaned: Dict[str, int] = {}
    for k, v in (answers or {}).items():
        if k not in valid_codes:
            continue
        try:
            iv = int(v)
        except (TypeError, ValueError):
            continue
        if 0 <= iv <= 5:
            cleaned[k] = iv

    scores = sv_scores(cleaned)
    bh = behavior_profile(db, student_id)
    alerts = sv_alerts(scores, bh)
    now = config.utcnow()

    rec = db.query(SurveyResponse).filter(SurveyResponse.student_id == student_id, SurveyResponse.wave == wave).first()
    if rec is None:
        rec = SurveyResponse(student_id=student_id, wave=wave, created_at=now)
        db.add(rec)

    rec.answers_json = json.dumps(cleaned, ensure_ascii=False)
    rec.scores_json = json.dumps(scores, ensure_ascii=False)
    rec.alerts_json = json.dumps(alerts, ensure_ascii=False)
    rec.updated_at = now
    if submit:
        rec.submitted_at = now
    db.commit()
    db.refresh(rec)

    return {
        "wave": wave,
        "submitted": rec.submitted_at is not None,
        "submitted_at": rec.submitted_at.isoformat() if rec.submitted_at else None,
        "answers": cleaned,
        "scores": scores,
        "alerts": alerts,
    }


def get_survey_response(db: Session, student_id: str, wave: str) -> Dict[str, Any]:
    if wave not in SV_WAVES:
        raise ValueError(f"Đợt khảo sát không hợp lệ: {wave}")
    rec = db.query(SurveyResponse).filter(SurveyResponse.student_id == student_id, SurveyResponse.wave == wave).first()
    return {
        "wave": wave,
        "meta": SV_WAVES[wave],
        "items": sv_items(wave),
        "submitted": bool(rec and rec.submitted_at is not None),
        "submitted_at": rec.submitted_at.isoformat() if (rec and rec.submitted_at) else None,
        "answers": json.loads(rec.answers_json) if rec else {},
        "scores": json.loads(rec.scores_json) if rec else {},
        "alerts": json.loads(rec.alerts_json) if rec else [],
    }
