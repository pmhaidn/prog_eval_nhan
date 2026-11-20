# -*- coding: utf-8 -*-
"""
BÁO CÁO ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH CÁ NHÂN HÓA (PDF A4)
Khung Đánh giá Năng lực: PROG-COMP-AI-SPTH-2026
Tác giả / NCS: Nguyễn Trọng Nhân
"""

import io
import datetime

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, KeepTogether
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False


def generate_student_competency_pdf(submission_data: dict) -> bytes:
    """
    Tạo tệp PDF A4 báo cáo đánh giá năng lực lập trình của sinh viên.
    """
    if not HAS_REPORTLAB:
        return b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj 3 0 obj<</Type/Page/MediaBox[0 0 595 842]/Parent 2 0 R>>endobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000052 00000 n \n0000000101 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n178\n%%EOF"
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=17,
        leading=21,
        textColor=colors.HexColor('#1E293B'),
        alignment=TA_CENTER
    )
    sub_title = ParagraphStyle(
        'DocSub',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=13,
        textColor=colors.HexColor('#64748B'),
        alignment=TA_CENTER
    )
    section_head = ParagraphStyle(
        'SecHead',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#1D4ED8'),
        spaceBefore=10,
        spaceAfter=5
    )
    body_style = ParagraphStyle(
        'DocBody',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor('#334155'),
        alignment=TA_LEFT
    )
    bold_label = ParagraphStyle(
        'BoldLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor('#1E293B')
    )

    elements = []

    # 1. Header
    elements.append(Paragraph("TRƯỜNG ĐẠI HỌC SƯ PHẠM - ĐẠI HỌC ĐÀ NẴNG", sub_title))
    elements.append(Paragraph("KHOA TIN HỌC • HỆ THỐNG ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH CÓ AI TÁC TỬ", sub_title))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("BÁO CÁO KẾT QUẢ ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH", title_style))
    elements.append(Paragraph("Khung chuẩn: PROG-COMP-AI-SPTH-2026 (NCS Nguyễn Trọng Nhân)", sub_title))
    elements.append(Spacer(1, 8))
    elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#3B82F6'), spaceAfter=12))

    # 2. Thông tin Sinh viên & Bài nộp
    student_id = submission_data.get("student_id", "SPTH_SV_2026_01")
    student_name = submission_data.get("student_name", "Trần Văn Bình")
    task_title = submission_data.get("task_title", "Tìm kiếm phần tử trong mảng số nguyên xoay vòng")
    submitted_at = submission_data.get("submitted_at", datetime.datetime.now().strftime("%d/%m/%Y %H:%M"))
    tier = submission_data.get("competency_tier", "COMPETENT")
    avg_score = submission_data.get("overall_score", 3.2)

    tier_color = "#16A34A" if tier in ["EXPERT", "COMPETENT"] else "#D97706"

    info_data = [
        [
            Paragraph("<b>Mã Sinh viên:</b>", bold_label), Paragraph(student_id, body_style),
            Paragraph("<b>Họ và Tên:</b>", bold_label), Paragraph(student_name, body_style)
        ],
        [
            Paragraph("<b>Nhiệm vụ:</b>", bold_label), Paragraph(task_title, body_style),
            Paragraph("<b>Thời gian nộp:</b>", bold_label), Paragraph(submitted_at, body_style)
        ],
        [
            Paragraph("<b>Xếp loại năng lực:</b>", bold_label),
            Paragraph(f"<font color='{tier_color}'><b>{tier} ({avg_score:.1f}/4.0)</b></font>", bold_label),
            Paragraph("<b>Đối tượng:</b>", bold_label), Paragraph("Sư phạm Tin học K2025", body_style)
        ]
    ]

    info_table = Table(info_data, colWidths=[90, 180, 95, 155])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 12))

    # 3. Kết quả Chấm Sandbox & Kiểm thử Biên (Edge Cases)
    elements.append(Paragraph("1. KẾT QUẢ THỰC THI SANDBOX & KIỂM THỬ BIÊN (EDGE CASES)", section_head))

    std_pass = submission_data.get("tests_passed_ratio", 1.0) * 100
    edge_created = submission_data.get("custom_edge_tests_created", 2)
    edge_pass = submission_data.get("edge_passed_ratio", 1.0) * 100
    exec_time = submission_data.get("execution_time_ms", 0.08)

    test_data = [
        [Paragraph("Chỉ số kiểm thử", bold_label), Paragraph("Kết quả thực tế", bold_label), Paragraph("Chuẩn sư phạm", bold_label)],
        [Paragraph("Tỷ lệ đạt Test Cases chuẩn", body_style), Paragraph(f"<b>{std_pass:.1f}%</b>", body_style), Paragraph("100% (4/4 test)", body_style)],
        [Paragraph("Số lượng Test Biên tự thiết kế", body_style), Paragraph(f"<b>{edge_created}</b> test biên", body_style), Paragraph("Tối thiểu >= 2 test (RULE_MANDATORY_EDGE_CASE_TEST)", body_style)],
        [Paragraph("Tỷ lệ đạt Test Biên tự tạo", body_style), Paragraph(f"<b>{edge_pass:.1f}%</b>", body_style), Paragraph(">= 80%", body_style)],
        [Paragraph("Thời gian thực thi Sandbox", body_style), Paragraph(f"<b>{exec_time:.2f} ms</b>", body_style), Paragraph("Độ phức tạp O(log N) / O(N)", body_style)],
    ]
    test_table = Table(test_data, colWidths=[200, 160, 160])
    test_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EFF6FF')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 3.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
    ]))
    elements.append(test_table)
    elements.append(Spacer(1, 12))

    # 4. Telemetry Hành vi & Chỉ số Chống Lệ thuộc AI
    elements.append(Paragraph("2. TELEMETRY HÀNH VI & CHỈ SỐ CHỐNG LỆ THUỘC AI (AI DEPENDENCY)", section_head))

    self_edit = submission_data.get("self_edit_ratio", 1.0) * 100
    ai_sim = submission_data.get("ai_similarity", 0.0) * 100
    tracing_status = "ĐẠT (Passed)" if submission_data.get("code_tracing_passed", True) else "Chưa đạt"
    affect_state = submission_data.get("affective_state", "ENGAGED_FLOW")

    tele_data = [
        [Paragraph("Chỉ số Telemetry AI", bold_label), Paragraph("Giá trị quan sát", bold_label), Paragraph("Đánh giá quy tắc sư phạm", bold_label)],
        [Paragraph("Tỷ lệ tự gõ / chỉnh sửa (Self-edit)", body_style), Paragraph(f"<b>{self_edit:.1f}%</b>", body_style), Paragraph("Đạt chuẩn tự chủ (> 15%)" if self_edit >= 15 else "Nguy cơ copy-paste", body_style)],
        [Paragraph("Độ tương đồng với gợi ý AI (AI Sim)", body_style), Paragraph(f"<b>{ai_sim:.1f}%</b>", body_style), Paragraph("Bình thường (< 85%)" if ai_sim < 85 else "Cảnh báo lệ thuộc AI", body_style)],
        [Paragraph("Thử thách Code Tracing (Mental Exec)", body_style), Paragraph(f"<b>{tracing_status}</b>", body_style), Paragraph("Đã chứng minh hiểu sâu dòng mã", body_style)],
        [Paragraph("Trạng thái Cảm xúc học tập (Affect)", body_style), Paragraph(f"<b>{affect_state}</b>", body_style), Paragraph("Tập trung cao (Flow)", body_style)],
    ]
    tele_table = Table(tele_data, colWidths=[200, 160, 160])
    tele_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F5F3FF')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 3.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
    ]))
    elements.append(tele_table)
    elements.append(Spacer(1, 12))

    # 5. Phân tích 6 Tiêu chí Rubric PROG-COMP-AI-SPTH-2026
    elements.append(Paragraph("3. ĐÁNH GIÁ CHI TIẾT THEO 6 TIÊU CHÍ RUBRIC (0.0 - 4.0)", section_head))

    rubric_scores = submission_data.get("rubric_scores", {
        "D1": 3.5, "D2": 3.0, "D3": 3.5, "D4": 3.2, "D5": 3.0, "D6": 3.0
    })

    rubric_rows = [
        [Paragraph("Mã Tiêu chí", bold_label), Paragraph("Nội dung Năng lực Sư phạm Tin học", bold_label), Paragraph("Điểm (0-4)", bold_label), Paragraph("Mức độ", bold_label)],
        [Paragraph("D1", bold_label), Paragraph("Xác định I/O, điều kiện biên và bao quát bài toán", body_style), Paragraph(f"<b>{rubric_scores.get('D1', 3.5):.1f}</b>", body_style), Paragraph("Thành thạo", body_style)],
        [Paragraph("D2", bold_label), Paragraph("Phân rã bài toán và thiết kế thuật toán tối ưu O(log N)", body_style), Paragraph(f"<b>{rubric_scores.get('D2', 3.0):.1f}</b>", body_style), Paragraph("Đạt chuẩn", body_style)],
        [Paragraph("D3", bold_label), Paragraph("Chất lượng mã nguồn, quy chuẩn PEP8 và cấu trúc dữ liệu", body_style), Paragraph(f"<b>{rubric_scores.get('D3', 3.5):.1f}</b>", body_style), Paragraph("Thành thạo", body_style)],
        [Paragraph("D4", bold_label), Paragraph("Năng lực kiểm thử biên độc lập (Edge Case Design)", body_style), Paragraph(f"<b>{rubric_scores.get('D4', 3.2):.1f}</b>", body_style), Paragraph("Thành thạo", body_style)],
        [Paragraph("D5", bold_label), Paragraph("Sử dụng AI có trách nhiệm (Không copy-paste giải hộ)", body_style), Paragraph(f"<b>{rubric_scores.get('D5', 3.0):.1f}</b>", body_style), Paragraph("Đạt chuẩn", body_style)],
        [Paragraph("D6", bold_label), Paragraph("Giải thích mã nguồn & thực thi trong đầu (Code Tracing)", body_style), Paragraph(f"<b>{rubric_scores.get('D6', 3.0):.1f}</b>", body_style), Paragraph("Đạt chuẩn", body_style)],
    ]
    rubric_table = Table(rubric_rows, colWidths=[40, 310, 80, 90])
    rubric_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#FEF3C7')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(rubric_table)
    elements.append(Spacer(1, 14))

    # 6. Nhận xét Sư phạm & Khuyến nghị
    elements.append(Paragraph("4. NHẬN XÉT SƯ PHẠM & ĐỊNH HƯỚNG BƯỚC TIẾP THEO", section_head))
    rec_text = (
        f"Sinh viên <b>{student_name}</b> đã hoàn thành tốt nhiệm vụ lập trình, thể hiện tư duy thuật toán vững vàng "
        f"và đặc biệt là năng lực tự thiết kế các bộ dữ liệu kiểm thử biên (Edge Cases). "
        f"Trong quá trình tương tác, sinh viên đã chủ động tự lập trình (tỷ lệ chỉnh sửa {self_edit:.0f}%), "
        f"vượt qua thử thách giải thích mã nguồn Code Tracing và tuân thủ các quy tắc sư phạm chống lệ thuộc AI. "
        f"Khuyến nghị tiếp tục phát huy ở các bài toán đồ thị và quy hoạch động nâng cao."
    )
    elements.append(Paragraph(rec_text, body_style))
    elements.append(Spacer(1, 16))

    # 7. Chữ ký
    sig_data = [
        [Paragraph("", body_style), Paragraph("<i>Đà Nẵng, ngày " + datetime.datetime.now().strftime("%d tháng %m năm %Y") + "</i>", ParagraphStyle('DateP', parent=styles['Normal'], alignment=TA_CENTER, fontName='Helvetica-Oblique', fontSize=9))],
        [Paragraph("<b>SINH VIÊN XÁC NHẬN</b>", ParagraphStyle('SigSV', parent=styles['Normal'], alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=9.5)),
         Paragraph("<b>GIẢNG VIÊN ĐÁNH GIÁ</b>", ParagraphStyle('SigGV', parent=styles['Normal'], alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=9.5))],
        [Spacer(1, 30), Spacer(1, 30)],
        [Paragraph(f"<b>{student_name}</b>", ParagraphStyle('NameSV', parent=styles['Normal'], alignment=TA_CENTER, fontName='Helvetica', fontSize=9.5)),
         Paragraph("<b>NCS. Nguyễn Trọng Nhân</b>", ParagraphStyle('NameGV', parent=styles['Normal'], alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=9.5))]
    ]
    sig_table = Table(sig_data, colWidths=[260, 260])
    elements.append(KeepTogether([sig_table]))

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
