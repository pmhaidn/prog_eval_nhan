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
