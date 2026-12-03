# -*- coding: utf-8 -*-
"""
BÁO CÁO ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH CÁ NHÂN HÓA (PDF A4)
Khung Đánh giá Năng lực: PROG-COMP-AI-SPTH-2026

* Font Unicode (``packages.common.pdf_fonts``) để hiển thị tiếng Việt; mọi giá trị được escape.
* Tỷ lệ được truyền vào ở thang 0..1 (không nhân/chia lại); 0 vẫn là 0.
* Nhận xét: lấy từ đánh giá gần nhất của giảng viên (HITL) nếu có; nếu không, ghi rõ
  "Nhận xét tự động (chưa được giảng viên xác nhận)". Không in sẵn tên/chữ ký giảng viên.
"""

import datetime
import hashlib
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from packages.common import config, llm_gateway
from packages.common.pdf_fonts import escape_para, register_unicode_font

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, KeepTogether
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    HAS_REPORTLAB = True
except ImportError:  # pragma: no cover
    HAS_REPORTLAB = False

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AUTO_COMMENT_LABEL = "Nhận xét tự động (chưa được giảng viên xác nhận)"

DEFAULT_DOMAIN_LABELS = {
    "D1": "Nhận diện và Mô hình hóa Vấn đề",
    "D2": "Tư duy Thuật toán và Chiến lược Giải quyết",
    "D3": "Hiện thực hóa Chương trình và Chất lượng Mã nguồn",
    "D4": "Kiểm thử, Truy vết và Gỡ lỗi",
    "D5": "Đánh giá, Tối ưu hóa và Phản biện Lời giải",
    "D6": "Sử dụng AI có Trách nhiệm trong Lập trình và Dạy học",
}
LEVEL_VI = {1: "Khởi đầu", 2: "Đang phát triển", 3: "Thành thạo", 4: "Chuyên gia"}
DECISION_VI = {"accept": "Chấp nhận điểm AI", "adjust": "Điều chỉnh điểm", "reject": "Bác bỏ đánh giá AI"}


class ReportUnavailable(RuntimeError):
    pass


def _fmt_dt(v: Any) -> str:
    if isinstance(v, datetime.datetime):
        from packages.common.config import local_tz
        if v.tzinfo is None:
            v = v.replace(tzinfo=datetime.timezone.utc)
        return v.astimezone(local_tz()).strftime("%d/%m/%Y %H:%M")
    return "" if v is None else str(v)


def _pct(v: Optional[float]) -> str:
    return "—" if v is None else f"{float(v) * 100:.1f}%"


def _level(score: Optional[float]) -> int:
    if score is None:
        return 0
    if score >= 3.25:
        return 4
    if score >= 2.5:
        return 3
    if score >= 1.75:
        return 2
    return 1


def auto_comment(d: Dict[str, Any]) -> str:
    parts = []
    r = d.get("tests_passed_ratio") or 0.0
    parts.append(f"Bài nộp đạt {r * 100:.0f}% bộ test chuẩn (gồm test ẩn).")
    edges = int(d.get("custom_edge_tests_created") or 0)
    if edges >= 2:
        parts.append(f"Sinh viên đã tự thiết kế {edges} test biên hợp lệ.")
    else:
        parts.append(f"Sinh viên mới có {edges} test biên hợp lệ; cần bổ sung để đạt chuẩn tối thiểu 2.")
    se = d.get("self_edit_ratio")
    if se is None:
        parts.append("Không đủ dữ liệu telemetry gõ/dán để đánh giá tỷ lệ tự gõ.")
    else:
        parts.append(f"Tỷ lệ tự gõ (server) {se * 100:.0f}%.")
    if d.get("ai_dependency_flag"):
        parts.append("Có cảnh báo phụ thuộc AI; " + ("đã vượt qua thử thách Code Tracing." if d.get("code_tracing_passed")
                                                    else "chưa vượt qua thử thách Code Tracing."))
    weak = [k for k, v in (d.get("rubric_scores") or {}).items() if isinstance(v, (int, float)) and v < 2.5]
    if weak:
        parts.append("Các miền cần cải thiện: " + ", ".join(sorted(weak)) + ".")
    return " ".join(parts)


_NARRATIVE_MEM_CACHE: Dict[str, Dict[str, Any]] = {}


def build_student_brief(d: Dict[str, Any]) -> Dict[str, Any]:
    """Gom bộ số liệu gọn, trung thực (port từ report_ai.php: sr_brief)."""
    scores = d.get("rubric_scores") or {}
    bh = d.get("behavior_profile") or {}
    bh_summary = {
        k: {"ten": v.get("name"), "diem": v.get("score"), "muc": (v.get("level") or {}).get("label")}
        for k, v in (bh.get("metrics") or {}).items()
    }
    return {
        "task_title": d.get("task_title") or "",
        "attempt_number": int(d.get("attempt_number") or 1),
        "tests_passed_ratio": round(float(d.get("tests_passed_ratio") or 0.0), 4),
        "standard_tests_passed": int(d.get("standard_tests_passed") or 0),
        "standard_tests_total": int(d.get("standard_tests_total") or 0),
        "custom_edge_tests_created": int(d.get("custom_edge_tests_created") or 0),
        "edge_passed_ratio": None if d.get("edge_passed_ratio") is None else round(float(d["edge_passed_ratio"]), 4),
        "self_edit_ratio": None if d.get("self_edit_ratio") is None else round(float(d["self_edit_ratio"]), 4),
        "ai_similarity": round(float(d.get("ai_similarity") or 0.0), 4),
        "ai_dependency_flag": bool(d.get("ai_dependency_flag")),
        "code_tracing_passed": bool(d.get("code_tracing_passed")),
        "affective_state": str(d.get("affective_state") or "ENGAGED_FLOW"),
        "overall_score": d.get("overall_score"),
        "competency_tier": str(d.get("competency_tier") or "DEVELOPING"),
        "rubric_scores": {k: scores.get(k) for k in ("D1", "D2", "D3", "D4", "D5", "D6")},
        "behavior_avg": bh.get("average_score"),
        "behavior_metrics": bh_summary,
    }


def rules_narrative(brief: Dict[str, Any]) -> Dict[str, Any]:
    """Bộ sinh nhận xét sư phạm theo quy tắc xác định (fallback khi không dùng LLM)."""
    strengths: List[str] = []
    improvements: List[str] = []
    recommendations: List[str] = []

    std_ratio = float(brief.get("tests_passed_ratio") or 0.0)
    edges = int(brief.get("custom_edge_tests_created") or 0)
    se = brief.get("self_edit_ratio")
    sim = float(brief.get("ai_similarity") or 0.0)
    scores = brief.get("rubric_scores") or {}

    if std_ratio >= 1.0:
        strengths.append(
            f"Hoàn thành 100% test chuẩn ({brief.get('standard_tests_passed')}/{brief.get('standard_tests_total')})."
        )
    elif std_ratio >= 0.5:
        strengths.append(f"Đạt {std_ratio * 100:.0f}% test chuẩn, đã nắm được luồng xử lý cơ bản.")
    else:
        improvements.append(f"Tỷ lệ đạt test chuẩn mới ở mức {std_ratio * 100:.0f}%, cần rà soát lại logic cốt lõi.")
        recommendations.append("Đọc kỹ mô tả I/O và chạy thử từng trường hợp nhỏ trên Sandbox.")

    if edges >= 2:
        strengths.append(f"Chủ động thiết kế {edges} test biên hợp lệ (đạt chuẩn >= 2).")
    else:
        improvements.append(f"Mới tạo {edges} test biên hợp lệ (chưa đạt ngưỡng tối thiểu 2).")
        recommendations.append("Bổ sung ít nhất 2 test biên: đầu vào rỗng, giá trị âm hoặc cực trị.")

    if se is not None:
        if se >= 0.5:
            strengths.append(f"Mức độ tự chủ mã nguồn cao (tỷ lệ tự gõ {se * 100:.0f}%).")
        elif se < 0.15:
            improvements.append(f"Tỷ lệ tự gõ thấp ({se * 100:.0f}%), có dấu hiệu dán mã từ nguồn ngoài.")
            recommendations.append("Tự viết lại thuật toán từng bước và tự kiểm chứng bằng Code Tracing.")

    if sim > 0.85 and not brief.get("code_tracing_passed"):
        improvements.append(f"Độ tương đồng AI cao ({sim * 100:.0f}%) và chưa hoàn thành Code Tracing.")
        recommendations.append("Hoàn thành bài tập truy vết biến (Mental Execution) để chứng minh hiểu mã.")

    weak_domains = [k for k in ("D1", "D2", "D3", "D4", "D5", "D6")
                    if isinstance(scores.get(k), (int, float)) and scores[k] < 2.5]
    if weak_domains:
        improvements.append("Các miền Rubric dưới 2.5/4.0: " + ", ".join(weak_domains) + ".")
        recommendations.append("Ôn tập lại các tiêu chí thuộc miền " + ", ".join(weak_domains) + " ở bài kế tiếp.")

    if not strengths:
        strengths.append("Đã chủ động nộp bài và tham gia quy trình đánh giá thực nghiệm.")
    if not recommendations:
        recommendations.append("Thử thách thêm bài toán có độ phức tạp O(n) hoặc O(n log n) chặt hơn.")

    tier = brief.get("competency_tier") or "DEVELOPING"
    encouragement = (
        f"Bạn đang ở mức {tier}. Hãy duy trì thói quen tự kiểm thử biên và giải thích mã nguồn để tiến bộ bền vững."
    )
    return {
        "strengths": " ".join(strengths),
        "improvements": " ".join(improvements) if improvements else "Chưa ghi nhận điểm yếu nổi bật trong lượt nộp này.",
        "recommendations": " ".join(recommendations),
        "encouragement": encouragement,
        "source": "rules",
    }


def generate_pedagogical_narrative(
    submission_data: Dict[str, Any],
    allow_ai: bool = True,
    cache_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Sinh nhận xét 4 phần có cache theo hash của số liệu (port từ report_ai.php: sr_analysis)."""
    brief = build_student_brief(submission_data)
    key = hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:24]

    if key in _NARRATIVE_MEM_CACHE:
        return dict(_NARRATIVE_MEM_CACHE[key])

    cache_file = (cache_dir / f"narrative_{key}.json") if cache_dir else None
    if cache_file and cache_file.is_file():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(cached, dict) and "strengths" in cached:
                _NARRATIVE_MEM_CACHE[key] = cached
                return dict(cached)
        except Exception:
            pass

    fallback = rules_narrative(brief)
    result = fallback

    if allow_ai and llm_gateway.is_configured():
        sys_prompt = (
            "Bạn là giảng viên Sư phạm Tin học giàu kinh nghiệm, viết nhận xét cá nhân hóa cho sinh viên. "
            "Chỉ dựa trên số liệu JSON được cung cấp, tuyệt đối không bịa thêm số liệu. "
            "Văn phong tiếng Việt chuẩn, khích lệ, không dùng markdown hay LaTeX. "
            "Trả về JSON thuần gồm đúng 4 khóa chuỗi: strengths, improvements, recommendations, encouragement."
        )
        user_prompt = "Số liệu bài nộp (JSON):\n" + json.dumps(brief, ensure_ascii=False)
        res = llm_gateway.chat(
            [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
            fallback="",
        )
        if not res.fallback and res.text:
            try:
                raw = res.text.strip()
                if raw.startswith("```"):
                    raw = raw.strip("`").lstrip("json").strip()
                parsed = json.loads(raw)
                if all(isinstance(parsed.get(k), str) and parsed[k].strip()
                       for k in ("strengths", "improvements", "recommendations", "encouragement")):
                    result = {
                        "strengths": parsed["strengths"].strip(),
                        "improvements": parsed["improvements"].strip(),
                        "recommendations": parsed["recommendations"].strip(),
                        "encouragement": parsed["encouragement"].strip(),
                        "source": "ai",
                    }
            except Exception:
                result = fallback

    _NARRATIVE_MEM_CACHE[key] = result
    if cache_file:
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    return dict(result)


def generate_student_competency_pdf(submission_data: Dict[str, Any]) -> bytes:
    """Tạo tệp PDF A4 báo cáo đánh giá năng lực lập trình của sinh viên."""
    if not HAS_REPORTLAB:
        raise ReportUnavailable("reportlab chưa được cài đặt")
    font, font_bold = register_unicode_font(str(PROJECT_ROOT))
    E = escape_para
    d = submission_data
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36,
                            title="Báo cáo năng lực lập trình")
    styles = getSampleStyleSheet()

    def ps(name, **kw):
        base = dict(parent=styles['Normal'], fontName=font, fontSize=9.5, leading=13.5,
                    textColor=colors.HexColor('#334155'), alignment=TA_LEFT)
        base.update(kw)
        return ParagraphStyle(name, **base)

    title_style = ps('DocTitle', fontName=font_bold, fontSize=16, leading=21, textColor=colors.HexColor('#1E293B'),
                     alignment=TA_CENTER)
    sub_title = ps('DocSub', fontSize=10, leading=13, textColor=colors.HexColor('#64748B'), alignment=TA_CENTER)
    section_head = ps('SecHead', fontName=font_bold, fontSize=12, leading=16, textColor=colors.HexColor('#1D4ED8'),
                      spaceBefore=10, spaceAfter=5)
    body = ps('DocBody')
    bold = ps('BoldLabel', fontName=font_bold, textColor=colors.HexColor('#1E293B'))
    center = ps('Center', alignment=TA_CENTER)
    center_b = ps('CenterB', fontName=font_bold, alignment=TA_CENTER)

    def P(text, style=body):
        return Paragraph(E(text), style)

    def B(text, style=body):  # bold value, escaped
        return Paragraph(f"<b>{E(text)}</b>", style)

    el = []
    el.append(P("TRƯỜNG ĐẠI HỌC SƯ PHẠM - ĐẠI HỌC ĐÀ NẴNG", sub_title))
    el.append(P("HỆ THỐNG ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH CÓ AI TÁC TỬ", sub_title))
    el.append(Spacer(1, 6))
    el.append(P("BÁO CÁO KẾT QUẢ ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH", title_style))
    el.append(P(f"Khung chuẩn: {d.get('framework_id') or 'PROG-COMP-AI-SPTH-2026'} – "
                f"phương pháp chấm tự động: {d.get('scoring_method') or 'heuristic_v1'}", sub_title))
    el.append(Spacer(1, 8))
    el.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#3B82F6'), spaceAfter=12))

    tier = str(d.get("competency_tier") or "—")
    avg = d.get("overall_score")
    tier_color = "#16A34A" if tier in ("EXPERT", "PROFICIENT") else "#D97706"
    avg_txt = f"{avg:.2f}/4.0" if isinstance(avg, (int, float)) else "—"
    info = [
        [B("Mã Sinh viên:", bold), P(d.get("student_id")), B("Họ và Tên:", bold), P(d.get("student_name"))],
        [B("Nhiệm vụ:", bold), P(d.get("task_title")), B("Thời gian nộp:", bold), P(_fmt_dt(d.get("submitted_at")))],
        [B("Xếp loại (AI):", bold),
         Paragraph(f"<font color='{tier_color}'><b>{E(tier)} ({E(avg_txt)})</b></font>", bold),
         B("Học phần / lần nộp:", bold), P(f"{d.get('course_label') or '—'} / lần {d.get('attempt_number') or 1}")],
    ]
    t = Table(info, colWidths=[90, 180, 100, 150])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    el += [t, Spacer(1, 12)]

    grid = TableStyle([('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
                       ('TOPPADDING', (0, 0), (-1, -1), 3.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5)])

    # 1. Sandbox & edge tests
    el.append(P("1. KẾT QUẢ THỰC THI SANDBOX & KIỂM THỬ BIÊN (EDGE CASES)", section_head))
    std_pass = d.get("tests_passed_ratio") or 0.0
    std_n, std_total = d.get("standard_tests_passed") or 0, d.get("standard_tests_total") or 0
    edges = int(d.get("custom_edge_tests_created") or 0)
    rows = [
        [B("Chỉ số kiểm thử", bold), B("Kết quả thực tế", bold), B("Chuẩn sư phạm", bold)],
        [P("Tỷ lệ đạt test chuẩn (công khai + ẩn)"), B(f"{_pct(std_pass)} ({std_n}/{std_total})"), P("100%")],
        [P("Số test biên hợp lệ tự thiết kế"), B(f"{edges} test biên"),
         P(f"Tối thiểu >= {d.get('min_edge_tests') or 2} (RULE_MANDATORY_EDGE_CASE_TEST)")],
        [P("Tỷ lệ đạt test biên tự tạo"), B(_pct(d.get("edge_passed_ratio")) if edges else "—"), P(">= 80%")],
        [P("Thời gian thực thi sandbox"), B(f"{float(d.get('execution_time_ms') or 0.0):.2f} ms"), P("—")],
    ]
    t = Table(rows, colWidths=[200, 160, 160])
    t.setStyle(grid)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EFF6FF'))]))
    el += [t, Spacer(1, 12)]

    # 2. Telemetry
    el.append(P("2. TELEMETRY HÀNH VI (TÍNH Ở MÁY CHỦ) & CHỈ SỐ CHỐNG LỆ THUỘC AI", section_head))
    se = d.get("self_edit_ratio")
    sim = d.get("ai_similarity") or 0.0
    traced = bool(d.get("code_tracing_passed", False))
    dep = bool(d.get("ai_dependency_flag"))
    affect = str(d.get("affective_state") or "—")
    rows = [
        [B("Chỉ số", bold), B("Giá trị quan sát", bold), B("Nhận định", bold)],
        [P("Tỷ lệ tự gõ (typed / (typed + pasted))"), B(_pct(se)),
         P("Không đủ dữ liệu" if se is None else ("Đạt chuẩn tự chủ (>= 15%)" if se >= 0.15 else "Nguy cơ copy-paste"))],
        [P("Độ tương đồng với phản hồi trợ lý AI"), B(_pct(sim)),
         P("Bình thường (<= 85%)" if sim <= 0.85 else "Cảnh báo lệ thuộc AI")],
        [P("Thử thách Code Tracing"), B("ĐẠT" if traced else "Chưa đạt / chưa thực hiện"),
         P(("Bắt buộc do cảnh báo phụ thuộc AI" if dep else "Không bắt buộc"))],
        [P("Trạng thái cảm xúc (ước lượng)"), B(affect), P(f"Thời gian làm bài: {float(d.get('time_on_task_s') or 0):.0f} s")],
    ]
    t = Table(rows, colWidths=[200, 160, 160])
    t.setStyle(grid)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F5F3FF'))]))
    el += [t, Spacer(1, 12)]

    # 3. Rubric
    labels = {**DEFAULT_DOMAIN_LABELS, **(d.get("domain_labels") or {})}
    scores = d.get("rubric_scores") or {}
    teacher = d.get("teacher_review")
    tscores = (teacher or {}).get("scores") or {}
    el.append(P("3. ĐÁNH GIÁ CHI TIẾT THEO 6 MIỀN RUBRIC (THANG 1.0 - 4.0)", section_head))
    header = [B("Miền", bold), B("Nội dung năng lực", bold), B("Điểm AI", bold), B("Điểm GV", bold), B("Mức (AI)", bold)]
    rows = [header]
    for k in ["D1", "D2", "D3", "D4", "D5", "D6"]:
        v = scores.get(k)
        tv = tscores.get(k)
        rows.append([B(k, bold), P(labels.get(k, k)),
                     B(f"{v:.1f}" if isinstance(v, (int, float)) else "—"),
                     B(f"{tv:.1f}" if isinstance(tv, (int, float)) else "—"),
                     P(LEVEL_VI.get(_level(v), "—"))])
    t = Table(rows, colWidths=[36, 274, 60, 60, 90])
    t.setStyle(grid)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#FEF3C7'))]))
    el += [t, Spacer(1, 14)]

    # 4. Comment
    el.append(P("4. NHẬN XÉT SƯ PHẠM", section_head))
    expl_text = (d.get("pedagogical_explanation") or "").strip()
    if expl_text:
        el.append(B("Mã giả & Diễn giải Sư phạm của sinh viên (D2):", bold))
        el.append(P(expl_text[:1000] + ("..." if len(expl_text) > 1000 else "")))
        el.append(Spacer(1, 6))
    if teacher:
        el.append(B(f"Nhận xét của giảng viên ({DECISION_VI.get(teacher.get('decision'), teacher.get('decision'))}, "
                    f"{_fmt_dt(teacher.get('created_at'))})", bold))
        el.append(P(teacher.get("reason") or "(Không có nhận xét bằng lời)"))
    else:
        el.append(B(AUTO_COMMENT_LABEL, bold))
        el.append(P(auto_comment(d)))

    narrative = d.get("narrative") or generate_pedagogical_narrative(
        d, allow_ai=bool(d.get("allow_ai_narrative", False)), cache_dir=config.data_dir(PROJECT_ROOT) / "report_cache"
    )
    el.append(Spacer(1, 6))
    el.append(B("Phân tích chi tiết & Khuyến nghị (" + ("AI" if narrative.get("source") == "ai" else "Quy tắc") + "):", bold))
    el.append(P(f"• Điểm mạnh: {narrative.get('strengths', '')}"))
    el.append(P(f"• Cần cải thiện: {narrative.get('improvements', '')}"))
    el.append(P(f"• Khuyến nghị tiếp theo: {narrative.get('recommendations', '')}"))
    el.append(P(f"• Lời khích lệ: {narrative.get('encouragement', '')}"))
    el.append(Spacer(1, 16))

    # 5. Signature (no hard-coded names)
    reviewer = (teacher or {}).get("rater_name") or ""
    sig = [
        [P(""), Paragraph("<i>" + E("Ngày " + datetime.datetime.now().strftime("%d tháng %m năm %Y")) + "</i>", center)],
        [P("SINH VIÊN", center_b), P("GIẢNG VIÊN ĐÁNH GIÁ", center_b)],
        [Spacer(1, 30), Spacer(1, 30)],
        [P(d.get("student_name") or "", center), P(reviewer or "(chưa có giảng viên xác nhận)", center)],
    ]
    el.append(KeepTogether([Table(sig, colWidths=[260, 260])]))

    doc.build(el)
    out = buffer.getvalue()
    buffer.close()
    return out


def _init_pdf_styles(title: str):
    if not HAS_REPORTLAB:
        raise ReportUnavailable("reportlab chưa được cài đặt")
    font, font_bold = register_unicode_font(str(PROJECT_ROOT))
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36, title=title)
    styles = getSampleStyleSheet()

    def ps(name, **kw):
        base = dict(parent=styles['Normal'], fontName=font, fontSize=9.5, leading=13.5,
                    textColor=colors.HexColor('#334155'), alignment=TA_LEFT)
        base.update(kw)
        return ParagraphStyle(name, **base)

    s = {
        "title": ps('DocTitle', fontName=font_bold, fontSize=15, leading=20, textColor=colors.HexColor('#1E293B'), alignment=TA_CENTER),
        "sub": ps('DocSub', fontSize=9.5, leading=13, textColor=colors.HexColor('#64748B'), alignment=TA_CENTER),
        "sec": ps('SecHead', fontName=font_bold, fontSize=11.5, leading=15, textColor=colors.HexColor('#1D4ED8'), spaceBefore=10, spaceAfter=5),
        "body": ps('DocBody'),
        "bold": ps('BoldLabel', fontName=font_bold, textColor=colors.HexColor('#1E293B')),
        "grid": TableStyle([('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
                            ('TOPPADDING', (0, 0), (-1, -1), 3.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5)]),
    }
    return buffer, doc, s


def generate_student_overall_pdf(data: Dict[str, Any]) -> bytes:
    """Tạo PDF A4 Báo cáo Tổng hợp Năng lực & Mô hình Người học 6D của sinh viên."""
    buffer, doc, s = _init_pdf_styles("Báo cáo tổng hợp năng lực sinh viên")
    E = escape_para
    P = lambda txt: Paragraph(E(txt), s["body"])
    B = lambda txt: Paragraph(f"<b>{E(txt)}</b>", s["bold"])

    el = [
        P("TRƯỜNG ĐẠI HỌC SƯ PHẠM - ĐẠI HỌC ĐÀ NẴNG"),
        Paragraph(E("BÁO CÁO TỔNG HỢP NĂNG LỰC & MÔ HÌNH NGƯỜI HỌC 6 CHIỀU"), s["title"]),
        Paragraph(E(f"Khung chuẩn: PROG-COMP-AI-SPTH-2026 • Ngày xuất: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}"), s["sub"]),
        Spacer(1, 8),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#3B82F6'), spaceAfter=10),
    ]

    info = [
        [B("Mã sinh viên:"), P(data.get("student_id")), B("Họ và tên:"), P(data.get("student_name"))],
        [B("Số lượt nộp:"), P(str(data.get("submissions_count") or 0)), B("Nhóm TN/ĐC:"), P(data.get("study_group_label") or "—")],
    ]
    t = Table(info, colWidths=[95, 165, 95, 165])
    t.setStyle(s["grid"])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC'))]))
    el += [t, Spacer(1, 10)]

    # 1. 6D Learner Model
    el.append(Paragraph(E("1. MÔ HÌNH NGƯỜI HỌC 6 CHIỀU (THANG 0 – 100)"), s["sec"]))
    rows = [[B("Chiều năng lực"), B("Điểm"), B("Đánh giá")]]
    for dim in data.get("dimensions") or []:
        sc = dim.get("score")
        rows.append([P(dim.get("name")), B(str(sc) if sc is not None else "—"), P(dim.get("level") or "—")])
    t = Table(rows, colWidths=[280, 90, 150])
    t.setStyle(s["grid"])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EFF6FF'))]))
    el += [t, Spacer(1, 10)]

    # 2. Skill Mastery
    el.append(Paragraph(E("2. TIẾN ĐỘ LÀM CHỦ KỸ NĂNG THUẬT TOÁN (BKT & LEITNER)"), s["sec"]))
    skills = data.get("skills") or []
    if skills:
        rows = [[B("Kỹ năng"), B("Mức thành thạo"), B("Hộp Leitner"), B("Số lần luyện")]]
        for sk in skills:
            rows.append([P(sk.get("skill_name") or sk.get("skill_key")),
                         B(f"{round(float(sk.get('mastery_prob', 0.2)) * 100)}%"),
                         P(f"Hộp {sk.get('box', 1)}"), P(str(sk.get("attempts", 0)))])
        t = Table(rows, colWidths=[230, 100, 95, 95])
        t.setStyle(s["grid"])
        t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F5F3FF'))]))
        el.append(t)
    else:
        el.append(P("Chưa có dữ liệu kỹ năng (hãy nộp bài đầu tiên trên Web IDE)."))
    el.append(Spacer(1, 10))

    # 3. Behavior Profile
    bh = data.get("behavior") or {}
    el.append(Paragraph(E(f"3. CHỈ SỐ HÀNH VI IDE 30 NGÀY (TB: {bh.get('average_score') if bh.get('average_score') is not None else '—'}/100)"), s["sec"]))
    metrics = (bh.get("metrics") or {}).values()
    if metrics:
        rows = [[B("Chỉ số hành vi"), B("Điểm (/100)"), B("Chi tiết")]]
        for m in metrics:
            rows.append([P(m.get("label")), B(str(m.get("score")) if m.get("score") is not None else "—"), P(m.get("detail") or "")])
        t = Table(rows, colWidths=[180, 80, 260])
        t.setStyle(s["grid"])
        t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#FEF3C7'))]))
        el.append(t)
    el.append(Spacer(1, 10))

    # 4. Needs / Recommendations
    needs = data.get("needs") or []
    el.append(Paragraph(E("4. KHUYẾN NGHỊ RÈN LUYỆN CÁ NHÂN HÓA"), s["sec"]))
    if needs:
        for n in needs:
            el.append(P(f"• [{str(n.get('priority', '')).upper()}] {n.get('title', '')}"))
    else:
        el.append(P("• Duy trì nhịp độ luyện tập hiện tại và tiếp tục tự thiết kế test biên đa dạng."))

    doc.build(el)
    out = buffer.getvalue()
    buffer.close()
    return out


def generate_class_report_pdf(data: Dict[str, Any]) -> bytes:
    """Tạo PDF A4 Báo cáo Tổng hợp Lớp & So sánh Nhóm Thực nghiệm (TN) / Đối chứng (ĐC)."""
    buffer, doc, s = _init_pdf_styles("Báo cáo tổng hợp lớp TN/ĐC")
    E = escape_para
    P = lambda txt: Paragraph(E(txt), s["body"])
    B = lambda txt: Paragraph(f"<b>{E(txt)}</b>", s["bold"])

    el = [
        Paragraph(E("BÁO CÁO TỔNG HỢP LỚP & SO SÁNH THỰC NGHIỆM (TN / ĐC)"), s["title"]),
        Paragraph(E(f"Khung chuẩn: PROG-COMP-AI-SPTH-2026 • Ngày xuất: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}"), s["sub"]),
        Spacer(1, 8),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#3B82F6'), spaceAfter=10),
    ]

    summary = data.get("summary") or {}
    exp = summary.get("experimental") or {}
    ctrl = summary.get("control") or {}
    el.append(Paragraph(E("1. TỔNG HỢP SO SÁNH NHÓM THỰC NGHIỆM (TN) VÀ ĐỐI CHỨNG (ĐC)"), s["sec"]))
    sum_rows = [
        [B("Nhóm"), B("Số SV"), B("Lượt nộp"), B("Rubric TB"), B("Test chuẩn TB"), B("Test biên TB")],
        [B("Thực nghiệm (TN)"), P(str(exp.get("students_count", 0))), P(str(exp.get("submissions_count", 0))),
         B(str(exp.get("avg_rubric_score") if exp.get("avg_rubric_score") is not None else "—")),
         P(_pct(exp.get("avg_tests_passed_ratio"))), P(str(exp.get("avg_edge_tests") if exp.get("avg_edge_tests") is not None else "—"))],
        [B("Đối chứng (ĐC)"), P(str(ctrl.get("students_count", 0))), P(str(ctrl.get("submissions_count", 0))),
         B(str(ctrl.get("avg_rubric_score") if ctrl.get("avg_rubric_score") is not None else "—")),
         P(_pct(ctrl.get("avg_tests_passed_ratio"))), P(str(ctrl.get("avg_edge_tests") if ctrl.get("avg_edge_tests") is not None else "—"))],
    ]
    t = Table(sum_rows, colWidths=[125, 55, 65, 85, 95, 95])
    t.setStyle(s["grid"])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EFF6FF'))]))
    el += [t, Spacer(1, 12)]

    el.append(Paragraph(E("2. BẢNG KẾT QUẢ CHI TIẾT TỪNG SINH VIÊN"), s["sec"]))
    rows = [[B("Sinh viên"), B("Nhóm"), B("Nộp/Đạt"), B("Biên TB"), B("Rubric TB"), B("Xếp loại")]]
    for r in data.get("rows") or []:
        grp = "TN" if r.get("study_group") == "EXPERIMENTAL" else ("ĐC" if r.get("study_group") == "CONTROL" else "—")
        rows.append([
            P(f"{r.get('full_name', '')} ({r.get('username', '')})"),
            P(grp),
            P(f"{r.get('submissions_count', 0)}/{r.get('tasks_passed', 0)}"),
            P(str(r.get("avg_edge_tests") if r.get("avg_edge_tests") is not None else "—")),
            B(str(r.get("avg_rubric_score") if r.get("avg_rubric_score") is not None else "—")),
            P((r.get("rank") or {}).get("label") or "—"),
        ])
    if len(rows) == 1:
        el.append(P("Chưa có dữ liệu sinh viên trong lớp."))
    else:
        t = Table(rows, colWidths=[175, 45, 65, 65, 70, 100])
        t.setStyle(s["grid"])
        t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F8FAFC'))]))
        el.append(t)

    doc.build(el)
    out = buffer.getvalue()
    buffer.close()
    return out
