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
├── packages/common/                # Thư viện dùng chung: config, auth, sandbox, LLM gateway, research tables/export
├── tenant_config/                  # Rubric D1–D6, quy tắc sư phạm (ngưỡng), prompt tác tử
├── test_prog_eval_system.py        # Bộ kiểm thử gốc (đã cập nhật cho telemetry/tracing phía máy chủ)
├── test_phase1_readiness.py        # Kiểm thử Phase 1 (auth, nhóm TN/ĐC, đồng thuận, test ẩn, AI, HITL, export, PDF)
├── requirements.txt                # Thư viện phụ thuộc
├── Dockerfile                      # Đóng gói Docker Container
├── render.yaml                     # Cấu hình triển khai Cloud Render
├── SPEC.md                         # Đặc tả kỹ thuật đề tài
└── REFERENCES.md                   # Tài liệu tham chiếu
```

---

## 3. Hướng dẫn Chạy Ứng dụng & Kiểm thử

### Chạy Kiểm thử Tự động Toàn diện (luôn dùng CSDL tạm, không chạm `prog_eval_production.db`):
```bash
python -m unittest test_prog_eval_system test_phase1_readiness packages.common.tests_common_core packages.common.tests_common_sandbox
```

### Khởi chạy Máy chủ Web IDE & HITL Dashboard:
```bash
export ADMIN_USERNAME=... ADMIN_PASSWORD=...      # tài khoản quản trị đầu tiên (tự tạo nếu chưa có)
uvicorn run_prog_eval_app:app --host 127.0.0.1 --port 8000
```
Mọi trang/API (trừ `/login`, `/api/health`) yêu cầu đăng nhập.
- **Web IDE Sinh viên:** Truy cập `http://localhost:8000/` hoặc `http://localhost:8000/ide`
- **Cổng Giảng viên HITL:** Truy cập `http://localhost:8000/teacher`
- **Tài liệu API Swagger:** Truy cập `http://localhost:8000/docs`

---

## 4. Phase 1 changes (production readiness cho thực nghiệm thật)

### Biến môi trường
| Biến | Ý nghĩa |
| :--- | :--- |
| `APP_ENV` | `production` / `development` / `test` (cookie `Secure` khi production) |
| `DATA_DIR` | Thư mục chứa CSDL SQLite, khóa bí mật (mặc định `./data`; Render/Docker: `/var/data`) |
| `DATABASE_URL` | Ghi đè CSDL (ví dụ PostgreSQL). Nếu không đặt: `DATA_DIR/prog_eval_production.db` |
| `APP_SECRET_KEY` | Khóa ký JWT (nếu trống: sinh ngẫu nhiên, lưu `DATA_DIR/.secret_key`) |
| `RESEARCH_PSEUDONYM_KEY` | Khóa HMAC tạo mã nghiên cứu `P-xxxx` trong tệp xuất; giữ bí mật, tách khỏi dữ liệu |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `ADMIN_FULL_NAME` | Tạo tài khoản quản trị khi khởi động (nếu chưa có; mật khẩu được băm scrypt) |
| `SEED_DEMO_DATA=1`, `DEMO_USER_PASSWORD` | Chỉ cho môi trường demo: tạo 2 SV + 1 GV mẫu (mật khẩu ngẫu nhiên in ra log nếu không đặt) |
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` (+ `LLM_TIMEOUT_S`, `LLM_TEMPERATURE`, `LLM_MAX_TOKENS`) | Trợ giảng AI (API tương thích OpenAI). Không có khóa -> dùng mẫu gợi ý Socratic |
| `CORS_ORIGINS` | Danh sách origin được phép (mặc định: không bật CORS) |
| `SANDBOX_TIMEOUT_S`, `SANDBOX_MEMORY_MB` | Giới hạn sandbox dùng chung |
| `CONSENT_VERSION`, `CONSENT_TEXT_PATH` | Phiên bản / nội dung phiếu đồng thuận |
| `PDF_FONT_REGULAR`, `PDF_FONT_BOLD` | Font TTF Unicode cho PDF (Docker cài sẵn DejaVu) |
| `TOKEN_TTL_HOURS`, `LOCAL_TZ` | Thời hạn phiên đăng nhập, múi giờ phân tích |

Lưu ý: CSDL cũ ở thư mục gốc (`./prog_eval_production.db`) không còn được dùng mặc định; muốn dùng lại hãy chép vào `DATA_DIR` hoặc đặt `DATABASE_URL`. Cột mới được thêm tự động (migration cộng thêm, không xóa dữ liệu).

### Vai trò
- `student`: Web IDE (`/`), chỉ xem dữ liệu của chính mình.
- `instructor`: Cổng giảng viên (`/teacher`): hàng chờ thẩm định HITL, chi tiết bằng chứng, phiếu thẩm định, độ tin cậy giữa người chấm, xuất CSV/PDF, tạo tài khoản sinh viên, quản lý học phần/nhóm (`/api/study/*`).
- `admin`: như instructor + tạo tài khoản giảng viên, xem `/api/study/audit`.

### Quy trình thực nghiệm
1. Đặt `ADMIN_USERNAME`/`ADMIN_PASSWORD`, khởi động, đăng nhập `/login`.
2. Tạo học phần: `POST /api/study/courses {code, name, term}`.
3. Tạo sinh viên ở `/teacher` (từng người hoặc dán CSV `username,full_name`); mật khẩu tạm chỉ hiện một lần, sinh viên đổi bằng `POST /api/auth/change-password`.
4. Chia nhóm cân bằng ngẫu nhiên: `POST /api/study/enrollments/auto-assign {course_id, user_ids, experiment_round, seed}` (TN = `EXPERIMENTAL`, ĐC = `CONTROL`).
5. Sinh viên đăng nhập, quyết định đồng thuận (hộp thoại tự hiện). Nhóm ĐC: không có trợ lý AI, không hiện cảnh báo/can thiệp sư phạm, không bắt Code Tracing; hệ thống vẫn ghi sự kiện, chấm điểm và lưu cờ quy tắc để phân tích.
6. Thu dữ liệu; giảng viên thẩm định rubric (người chấm chính + người chấm độc lập để tính kappa).
7. Xuất: `/api/teacher/export-spss` (một dòng/bài nộp, chỉ người đồng thuận, mã `P-xxxx`, không họ tên) + `/api/teacher/export-spss/codebook.csv`; sự kiện thô/LLM/nhóm: `/api/study/export/*.csv`.

### Những gì đã thay đổi
- Sandbox: `code_sandbox.py` uỷ quyền cho `packages.common.safe_sandbox` (không ghi tệp test vào thư mục chạy). Test biên của SV được chạy trên lời giải mẫu trong sandbox để kiểm tra đầu vào hợp lệ và kết quả mong đợi khai báo; chỉ đếm test hợp lệ, phân biệt, khác test mẫu công khai.
- Test ẩn: `GET /api/tasks/{id}` chỉ trả test công khai; test ẩn và lời giải mẫu không rời máy chủ.
- Trợ giảng AI: `llm_gateway.chat` + prompt tenant (`pedagogical_guard`, `scaffolding_agent`) + ngữ cảnh bài, bộ lọc RULE_NO_DIRECT_CODE_SOLUTION, bậc giàn giáo theo số lần thất bại liên tiếp (Hint 1 → Hint 2 ở ≥3 → Hint 3 ở ≥5), ghi mọi lượt vào `llm_interaction_logs`. Đã bỏ nút "Dán mã vào IDE" và trường lời giải mẫu.
- Telemetry tính ở máy chủ từ `event_logs` (typed/pasted chars, tỷ lệ tự gõ, thời gian hoạt động, khoảng nghỉ, độ tương đồng với phản hồi LLM của chính SV). Các trường telemetry do trình duyệt gửi trong bài nộp bị bỏ qua; `setValue` không còn bị tính là gõ phím.
- Code Tracing: thử thách là bản thể lưu ở máy chủ (đáp án không gửi về trình duyệt), mỗi bản thể trả lời một lần, so khớp chính xác sau chuẩn hoá, có câu "dự đoán đầu ra" chạy chính hàm SV đã nộp. `code_tracing_passed` chỉ đúng khi có log đạt sau cảnh báo phụ thuộc AI gần nhất.
- Quy tắc & rubric đọc từ `tenant_config` (RULE_MANDATORY_EDGE_CASE_TEST: `< 2` test biên hợp lệ, khớp thông điệp). Điểm rubric là heuristic (`scoring_method=heuristic_v1`) kèm bằng chứng từng miền.
- HITL: bảng `rubric_reviews`, API hàng chờ/chi tiết/thẩm định/độ đồng thuận (% + kappa trọng số bậc hai), có audit log; điểm AI không bị sửa.
- Lưu `attempt_number`, `run_logs` (mã ≤ 20KB + tỷ lệ đạt) cho mỗi lần chạy thử; PDF dùng font Unicode, escape dữ liệu, 404 khi không có bài nộp, nhận xét giảng viên hoặc ghi rõ "Nhận xét tự động (chưa được giảng viên xác nhận)".

### Còn mang tính demo / tổng hợp
- Điểm D1–D6 tự động là heuristic chưa được kiểm định; trạng thái cảm xúc là ước lượng từ thời gian/lỗi, không phải đo cảm xúc.
- Hai bài toán mẫu và bộ câu hỏi truy vết soạn sẵn mới có cho hai bài này; bài mới chỉ có câu "dự đoán đầu ra".
- Telemetry gõ/dán vẫn xuất phát từ trình duyệt (có thể bị giả mạo bởi người dùng am hiểu); máy chủ chỉ không tin các chỉ số tổng hợp do trình duyệt tự khai.
