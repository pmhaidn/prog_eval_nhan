# HỆ THỐNG ĐÁNH GIÁ NĂNG LỰC LẬP TRÌNH VỚI AI TÁC TỬ
**Đề tài Luận án Tiến sĩ Sư phạm Tin học - NCS Nguyễn Trọng Nhân**
*Mã Tenant Core:* `prog_eval_agent` | *Mã Dự án Project Flow:* `proj-1794859734576`

---

## 1. Giới thiệu Tổng quan
Hệ thống là ứng dụng Web độc lập phục vụ thực nghiệm sư phạm đánh giá năng lực lập trình trong bối cảnh AI hỗ trợ cho sinh viên ngành Sư phạm Tin học (Pre-service Computer Science Teachers).

Hệ thống tích hợp:
- **Web IDE nộp bài:** Soạn thảo code Python 3.11 trực quan, hiển thị đề bài, ràng buộc $O(N)$ và gợi ý các trường hợp biên.
- **Sandbox Chấm Test Case Tự động:** Môi trường sandbox cô lập kiểm tra an toàn AST (chặn `os`, `eval`, `input`), đo thời gian chạy (ms), bộ nhớ (KB) và tự động so khớp kết quả.
- **Trình Quản lý & Phân tích Test Biên (Edge Case Suite):** Cho phép sinh viên tự thiết kế các test case đặc biệt (mảng rỗng, giá trị âm, cực trị, trùng lặp...) và đếm chính xác chỉ số `custom_edge_tests_created`.
- **Bộ Phát hiện Phụ thuộc AI (Copy-Paste > 85%) & Thử thách Code Tracing (`task-1794859763195`):**
  - Giám sát telemetry thời gian thực: tính toán `student_self_edit_ratio` và `ai_prompt_copy_paste_similarity`.
  - Kích hoạt quy tắc `RULE_AI_DEPENDENCY_WARNING` khi phát hiện copy-paste > 85%, chặn nộp bài và yêu cầu hoàn thành bài tập **Mental Execution / Code Tracing** (giải thích từng dòng mã và truy vết biến).
  - Tự động nhận diện cảm xúc không xâm lấn (**Non-Intrusive Affect Detection**): phát hiện trạng thái bối rối (`CONFUSED_STRUGGLING`) và nản chí (`FRUSTRATED_STUCK`) khi debug kéo dài (> 150s) để can thiệp giàn giáo thấu cảm Socratic.
- **Cơ chế Can thiệp Sư phạm Chống Lệ thuộc AI:** Tự động kích hoạt quy tắc `RULE_MANDATORY_EDGE_CASE_TEST` khi bài làm pass test chuẩn nhưng chưa tự tạo tối thiểu 2 test biên.
- **Khung Năng lực Rubric PROG-COMP-AI-SPTH-2026:** Đánh giá tự động 6 miền D1 - D6.
- **Cổng Giảng viên HITL & Xuất SPSS:** Giám sát nhật ký nộp bài, telemetry AI, trạng thái cảm xúc và xuất khẩu dữ liệu `.csv` phục vụ kiểm định nghiên cứu.

---

## 2. Cấu trúc Thư mục
```
prog_eval_nhan/
├── packages/
│   └── eval_engine/
│       ├── __init__.py
│       ├── database.py             # SQLite ORM (Users, Tasks, Submissions, RuleLogs, TracingLogs, AffectiveLogs)
│       ├── code_sandbox.py         # Sandbox cô lập thực thi Python & AST Security
│       ├── edge_case_analyzer.py   # Phân loại & đếm custom_edge_tests_created
│       ├── pedagogical_guard.py    # Bộ 4 quy tắc sư phạm (RULE_MANDATORY_EDGE_CASE_TEST & RULE_AI_DEPENDENCY_WARNING)
│       ├── ai_dependency_detector.py # Telemetry gõ/dán, tính self_edit_ratio, ai_similarity & nhận diện cảm xúc affect
│       ├── code_tracing_engine.py  # Sinh & thẩm định bài tập Code Tracing / Mental Execution
│       ├── rubric_evaluator.py     # Đánh giá 6 miền Rubric PROG-COMP-AI-SPTH-2026
│       └── db_seeder.py            # Dữ liệu mẫu bài toán và người dùng thực nghiệm
├── run_prog_eval_app.py            # Ứng dụng Web FastAPI hoàn chỉnh (Web IDE & HITL Portal)
├── test_prog_eval_system.py        # Bộ kiểm thử tự động 13/13 test cases passed
├── requirements.txt                # Thư viện phụ thuộc
├── Dockerfile                      # Đóng gói Docker Container
├── render.yaml                     # Cấu hình triển khai Cloud Render
├── SPEC.md                         # Đặc tả kỹ thuật đề tài
└── REFERENCES.md                   # Tài liệu tham chiếu
```

---

## 3. Hướng dẫn Chạy Ứng dụng & Kiểm thử

### Chạy Kiểm thử Tự động Toàn diện:
```bash
python -m unittest test_prog_eval_system.py
```

### Khởi chạy Máy chủ Web IDE & HITL Dashboard:
```bash
uvicorn run_prog_eval_app:app --host 0.0.0.0 --port 8000
```
- **Web IDE Sinh viên:** Truy cập `http://localhost:8000/` hoặc `http://localhost:8000/ide`
- **Cổng Giảng viên HITL:** Truy cập `http://localhost:8000/teacher`
- **Tài liệu API Swagger:** Truy cập `http://localhost:8000/docs`
