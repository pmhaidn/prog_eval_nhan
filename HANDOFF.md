# HANDOFF — Trạng thái Hiện tại `prog_eval_nhan`

- **Cập nhật lần cuối:** 2026-12-03

## 1. Những gì đã hoàn thành
1. **Core Web IDE & Sandbox:** Hoàn thiện `code_sandbox.py`, `edge_case_analyzer.py`, `pedagogical_guard.py`, `ai_dependency_detector.py`, `code_tracing_engine.py`, `rubric_evaluator.py`.
2. **Phase 1 Production Readiness:** Đăng nhập JWT/scrypt, RBAC (`student`, `instructor`, `admin`), phân nhóm TN/ĐC, phiếu đồng thuận (`consent`), test ẩn, HITL review + Kappa, xuất SPSS CSV + Codebook, xuất PDF A4 Unicode (`report_generator.py`).
3. **Tính năng mới port từ `adapt-learning`:**
   - Bảng `LearnerCheckin` & `CareNote` trong `packages/eval_engine/database.py`.
   - Module `packages/eval_engine/student_care.py` (`compute_student_care_board` xếp hạng ưu tiên `red`/`amber`/`green` kết hợp cảm xúc hệ thống, lệ thuộc AI, thiếu test biên, inactive và check-in tự báo cáo).
   - Endpoints: `POST /api/student/checkin`, `GET /api/student/checkins`, `GET /api/teacher/care-board`, `POST /api/teacher/care-notes`, `GET /api/teacher/export-checkins.csv`.
   - UI: Micro Check-in card trong modal kết quả `/ide` và Sổ Quan tâm (Care Board) trong `/teacher`.
4. **Hoàn thành Bước 1 (Task 1 & Task 2 port từ `adapt-learning`):**
   - `packages/eval_engine/behavior_metrics.py`: Hồ sơ hành vi lập trình 6 chỉ số (`self_reliance`, `edge_testing`, `debug_persistence`, `ai_integrity`, `consistency`, `reflection`), phân ngưỡng `bh_level()` và lời khuyên `bh_advice()`.
   - API mới: `GET /api/student/my-behavior` và `GET /api/teacher/student-profile/{student_id}`.
   - Nâng cấp `packages/eval_engine/report_generator.py`: thêm `build_student_brief()`, `rules_narrative()`, `generate_pedagogical_narrative()` (có hash cache + LLM gateway + fallback quy tắc) và nhúng trực tiếp phân tích 4 phần vào PDF A4 (`/api/teacher/export-pdf/{sub_id}`).
5. **Hoàn thành Bước 2 (Task 3 — Khảo sát 3 đợt T0–T1–T2):**
   - Bảng `SurveyResponse` trong `packages/eval_engine/database.py` và module `packages/eval_engine/survey_3wave.py` (9 constructs: `PSE, ECT, AIA, SRL, CXTC, CXTIC, PED, KVHQ, YDSD`, hỗ trợ đảo chiều `rev` và cảnh báo chéo `sv_alerts()` đối chiếu với telemetry IDE).
   - API mới: `GET /api/student/survey/{wave}`, `POST /api/student/survey/{wave}`, `GET /api/teacher/export-survey.csv` (ẩn danh theo consent).
6. **Hoàn thành Bước 3 (Task 4 & Task 5):**
   - `packages/eval_engine/skill_mastery.py` + bảng `SkillMastery`: cập nhật xác suất thành thạo & hộp Leitner (`0..5`, `REVIEW_DAYS = [0,1,3,7,14,30]`) sau mỗi lượt nộp bài, gợi ý bài toán tiếp theo (ẩn với nhóm `CONTROL`).
   - `packages/eval_engine/learner_profile.py` + bảng `LearnerProfile`, `AdaptiveAssignment`: mô hình người học 6 chiều, tự động phát hiện nhu cầu (`edge_case_drill`, `code_tracing_drill`, `scaffolding_support`, `algorithm_practice`), giao nhiệm vụ thích ứng và tự động nghiệm thu khi nộp bài đạt chuẩn.
   - API mới: `GET /api/student/skills`, `GET/POST /api/student/profile`, `GET /api/teacher/learner-model/{student_id}`, `POST /api/teacher/adapt-assign`.
7. **Hoàn thành Bước 4 (Task 6 — Báo cáo Tổng hợp Lớp / Nhóm TN–ĐC):**
   - `packages/eval_engine/class_report.py`: tổng hợp kết quả theo học phần & nhóm `EXPERIMENTAL` vs `CONTROL`, xếp hạng `report_rank()` và nhận xét tự động `report_comment()`.
   - API mới: `GET /api/teacher/class-report` và `GET /api/teacher/class-report.csv` (ẩn danh theo consent).
8. **Kiểm thử:** `python -m unittest test_prog_eval_system test_phase1_readiness test_care_and_checkin test_behavior_and_report test_survey_3wave test_mastery_and_profile test_class_report packages.common.tests_common_core packages.common.tests_common_sandbox` $\rightarrow$ **72/72 tests đạt (OK)**.

## 2. Những gì còn dang dở
- Toàn bộ 6 Task kế thừa tính năng từ `adapt-learning` đã hoàn thành 100% ở tầng backend/API/PDF/Test.
- Chỉ còn triển khai thực nghiệm chính thức trên lớp SV Sư phạm Tin học (`task-1794859769065`).

## 3. Bước tiếp theo cần thực hiện
1. Bổ sung UI phụ trợ trên `/ide` và `/teacher` (nếu cần hiển thị thêm tab Khảo sát 3 đợt / Bản đồ kỹ năng / Báo cáo lớp trực quan trên giao diện web).
2. Triển khai thực nghiệm sư phạm chính thức (`task-1794859769065`): tạo học phần, import danh sách SV, phân nhóm TN/ĐC, thu thập dữ liệu T0–T1–T2 và xuất SPSS.
