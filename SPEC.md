# ĐẶC TẢ KỸ THUẬT (SPEC): HỆ THỐNG ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH VỚI AI TÁC TỬ

* **Tác giả / NCS:** Nguyễn Trọng Nhân
* **Mã Tenant Core:** `prog_eval_agent`
* **Mã dự án Project Flow:** `proj-1794859734576` ([https://project.hailab.art](https://project.hailab.art))
* **Đối tượng thực nghiệm:** Sinh viên ngành Sư phạm Tin học (Pre-service Computer Science Teachers)

---

## 1. Mục tiêu & Phạm vi Hệ thống
Xây dựng nền tảng đánh giá toàn diện **năng lực lập trình trong bối cảnh có sự hỗ trợ của AI** cho sinh viên Sư phạm Tin học, giải quyết 3 bài toán cốt lõi:
1. Đánh giá sâu năng lực phân rã bài toán, lựa chọn thuật toán tối ưu $O(n)$ và viết mã giả theo chuẩn Rubric `PROG-COMP-AI-SPTH-2026`.
2. Ngăn ngừa tình trạng **lệ thuộc AI (AI Over-reliance)** và gian lận code bằng cơ chế chặn giải hộ và phát hiện copy-paste.
3. Rèn luyện tư duy kiểm thử biên (**Edge Case Testing**) và khả năng giải thích mã nguồn (**Code Tracing / Mental Execution**).

---

## 2. Kiến trúc Module & Thành phần Kỹ thuật

### 2.1. Khung Năng lực & Quy tắc Sư phạm (Đã hoàn thành trên Core)
* **Rubric số hóa (`PROG-COMP-AI-SPTH-2026`):** 4 mức độ (`level_1_novice` $\rightarrow$ `level_4_expert`) tập trung vào các miền:
  * `D1`: Nhận diện và Mô hình hóa Vấn đề (`D1.1` I/O & điều kiện biên, `D1.2` Phân rã bài toán).
  * `D2`: Tư duy Thuật toán và Chiến lược Giải quyết (`D2.1` Độ phức tạp $O(n)$, `D2.2` Mã giả & diễn giải sư phạm).
* **Bộ 4 Quy tắc Sư phạm (`PROG_EVAL_PEDAGOGICAL_RULE_GUARD`):**
  1. `RULE_NO_DIRECT_CODE_SOLUTION` (*CRITICAL*): Chặn AI trả lời nguyên code giải sẵn; chuyển sang phân rã giải thuật, mã giả (pseudocode) hoặc câu hỏi Socratic.
  2. `RULE_AI_DEPENDENCY_WARNING` (*HIGH*): Khi `ai_prompt_copy_paste_similarity > 0.85` và `student_self_edit_ratio < 0.15` $\rightarrow$ kích hoạt thử thách **Code Tracing**.
  3. `RULE_MANDATORY_EDGE_CASE_TEST` (*MEDIUM*): Khi `test_cases_passed_ratio >= 1.0` nhưng `custom_edge_tests_created == 0` $\rightarrow$ bắt buộc sinh viên tự viết tối thiểu 2 test biên (mảng rỗng, số âm, giá trị cực đại).
  4. `RULE_SCAFFOLDING_TIER_CONTROL` (*INFO*): Khi `student_stuck_attempts >= 3` $\rightarrow$ tự động nâng bậc giàn giáo từ `HINT_1_CONCEPTUAL` lên `HINT_2_ALGORITHMIC`.

### 2.2. Các Phân hệ Cần Phát triển Thành Sản phẩm Độc lập
1. **Web IDE & Sandbox Chấm Code / Edge Case Tự động (`task-1794859760140`):**
   * Trình soạn thảo code tích hợp nút chạy Test Case chuẩn và giao diện cho sinh viên tự nhập **Custom Edge Cases**.
   * Đo lường `test_cases_passed_ratio`, `custom_edge_tests_created`, thời gian thực thi và bộ nhớ.
2. **Bộ Phát hiện Phụ thuộc AI & Thử thách Code Tracing (`task-1794859763195`):**
   * Theo dõi telemetry thao tác trong IDE (tỷ lệ paste vs tự gõ `student_self_edit_ratio`, thời gian dừng `affect_slow = 150s`).
   * Khi kích hoạt `RULE_AI_DEPENDENCY_WARNING`, sinh bài tập *Mental Execution* (hỏi giá trị biến tại dòng $k$ hoặc dự đoán output với input cụ thể).
3. **Cổng Giảng viên HITL, Xuất SPSS & Báo cáo PDF A4 (`task-1794859766378`):**
   * Dashboard Giảng viên duyệt can thiệp sư phạm (HITL PIP), xem log vi phạm quy tắc AI và mức năng lực Rubric.
   * Xuất dữ liệu `.csv` phục vụ kiểm định SPSS/SmartPLS và xuất **Báo cáo Đánh giá Năng lực Cá nhân hóa PDF A4**.

---

## 3. Lộ trình Công việc trên Project Flow (`proj-1794859734576`)

| Mã Task | Công việc | Trạng thái |
| :--- | :--- | :--- |
| `task-1794859752148` | Số hóa Khung Năng lực Lập trình `PROG-COMP-AI-SPTH-2026` | `completed` (100%) |
| `task-1794859753952` | Xây dựng Bộ 4 Quy tắc Sư phạm Chống Lệ thuộc AI | `completed` (100%) |
| `task-1794859756065` | Thiết kế Prompt Tác tử Đánh giá Mã nguồn & Giàn giáo Socratic | `completed` (100%) |
| `task-1794859757833` | Kiểm thử Tích hợp Tenant `prog_eval_agent` trên Core | `completed` (100%) |
| `task-1794859760140` | Phát triển Web App Đánh giá Lập trình & Sandbox Test/Edge Case | `completed` (100%) |
| `task-1794859763195` | Tích hợp Bộ Phát hiện Phụ thuộc AI & Thử thách Code Tracing | `completed` (100%) |
| `task-1794859766378` | Xây dựng Cổng Giảng viên HITL, Xuất SPSS & Báo cáo PDF A4 | `completed` (Phase 1: thẩm định rubric người chấm chính/độc lập, kappa, xuất ẩn danh + codebook, PDF Unicode) |
| `task-1794859769065` | Triển khai Thực nghiệm Sư phạm SV Sư phạm Tin học & Bàn giao | `todo` |
