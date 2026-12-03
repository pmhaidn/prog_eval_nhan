# GOAL — Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử (`prog_eval_nhan`)

- **Tác giả / NCS:** Nguyễn Trọng Nhân (Luận án Tiến sĩ Sư phạm Tin học — ĐH Sư phạm, ĐH Đà Nẵng)
- **Mã Tenant Core:** `prog_eval_agent` | **Project Flow:** `proj-1794859734576`

## 1. Mục tiêu Tổng thể
Xây dựng nền tảng Web IDE & Đánh giá Năng lực Lập trình trong bối cảnh có AI hỗ trợ cho sinh viên ngành Sư phạm Tin học, giải quyết 3 bài toán cốt lõi:
1. Đánh giá sâu năng lực phân rã bài toán, tối ưu thuật toán $O(n)$, mã giả và kiểm thử biên theo khung Rubric `PROG-COMP-AI-SPTH-2026` (6 miền `D1`–`D6`).
2. Ngăn ngừa lệ thuộc AI (`RULE_NO_DIRECT_CODE_SOLUTION`, `RULE_AI_DEPENDENCY_WARNING` kích hoạt Code Tracing / Mental Execution) và ép buộc tư duy kiểm thử biên (`RULE_MANDATORY_EDGE_CASE_TEST`).
3. Phục vụ thực nghiệm sư phạm chuẩn nghiên cứu: phân nhóm TN/ĐC, đồng thuận nghiên cứu (`consent`), HITL thẩm định chéo (Inter-rater Kappa), xuất dữ liệu ẩn danh cho SPSS/SmartPLS và báo cáo PDF A4.

## 2. Yêu cầu Kỹ thuật & Nghiên cứu Bắt buộc
- **An toàn Sandbox & Dữ liệu:** Chặn AST nguy hiểm, tách biệt tuyệt đối `reference_solution` và `hidden` test cases khỏi trình duyệt; test tự động luôn chạy trên CSDL tạm (`_prog_eval_test_env.py`), không chạm `prog_eval_production.db`.
- **Telemetry phía máy chủ:** Mọi chỉ số `student_self_edit_ratio`, `ai_similarity`, `active_time_s`, `debug_duration_sec` phải tính ở server từ `EventLog`, không tin dữ liệu client tự tính.
- **Bảo mật & Đạo đức Nghiên cứu:** Không có mật khẩu mặc định; chỉ xuất dữ liệu SPSS cho sinh viên đã `consent = True`, ẩn danh `participant_id` bằng HMAC.

## 3. Danh sách Nhiệm vụ Cần Hoàn thành (Roadmap kế thừa từ `adapt-learning`)
- [x] Khung Rubric D1–D6, Bộ 4 quy tắc sư phạm, Web IDE + Sandbox + Edge Case + Code Tracing.
- [x] Phase 1 Production Readiness: Auth/RBAC, TN/ĐC, Consent, Hidden Tests, HITL Review + Kappa, SPSS Export + Codebook, PDF Unicode.
- [x] **Micro Check-in cảm xúc & độ khó** + **Sổ Quan tâm Sinh viên (Care Board)** + xuất `export-checkins.csv`.
- [x] **Task 1 — Hồ sơ Hành vi Lập trình (`behavior_metrics.py`):** Port cấu trúc `behavior_profile()` / `bh_advice()` từ `adapt-learning/app/behavior.php` sang 6 chỉ số IDE (tự gõ, viết test biên, độ bền debug, dùng AI lành mạnh, đều đặn, tự phản chiếu).
- [x] **Task 2 — Báo cáo AI Cá nhân hóa + Fallback Quy tắc (`report_generator.py`):** Port mô hình `sr_brief()` + `sr_analysis()` (cache theo hash JSON) + `sr_rules()` từ `adapt-learning/app/report_ai.php` để nhúng nhận xét sư phạm 4 phần vào PDF A4.
- [x] **Task 3 — Khảo sát Thực nghiệm 3 đợt T0–T1–T2 (`survey_3wave.py`):** Port `sv_items()`, `sv_scores()`, `sv_alerts()` từ `adapt-learning/app/survey.php` + `/api/teacher/export-survey.csv`.
- [x] **Task 4 — Bản đồ Kỹ năng Thuật toán & Ôn tập Ngắt quãng (`skill_mastery.py`):** Port `REVIEW_DAYS` / Leitner mastery từ `adapt-learning/app/mastery.php` theo chủ đề thuật toán.
- [x] **Task 5 — Hồ sơ Người học 6 chiều & Giao nhiệm vụ Thích ứng (`learner_profile.py`):** Port `learner_model()`, `learner_needs()`, `adapt_assign()` từ `adapt-learning/app/learner.php`.
- [x] **Task 6 — Báo cáo Tổng hợp Lớp / Nhóm TN–ĐC (`class_report.py`):** Port `class_report_data()`, `report_comment()`, `report_rank()` từ `adapt-learning/app/class_report.php` + `/api/teacher/class-report` & `/api/teacher/class-report.csv`.
- [ ] Triển khai thực nghiệm sư phạm chính thức với SV Sư phạm Tin học & bàn giao (`task-1794859769065`).
