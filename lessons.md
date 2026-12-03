# LESSONS LEARNED — `prog_eval_nhan`

Tài liệu ghi lại các bài học, lỗi đã gặp và nguyên tắc tránh lặp lại khi AI/dev chỉnh sửa `prog_eval_nhan`.

## 1. BOM UTF-8 khi đọc CSV xuất từ `research_export`
- **Vấn đề đã gặp:** `rx.to_csv()` thêm UTF-8 BOM (`\ufeff`) ở đầu file để Excel hiển thị đúng tiếng Việt. Khi test dùng `csv.DictReader(io.StringIO(resp.text))` mà không bỏ BOM, key cột đầu tiên bị thành `'\ufeffparticipant_id'`, gây `KeyError: 'participant_id'`.
- **Cách khắc phục:** Luôn dùng `resp.text.lstrip("\ufeff")` trước khi đưa vào `csv.DictReader`.

## 2. Không dùng `adapt-learning` (PHP) làm Core trực tiếp
- **Bài học:** `D:\project\adapt-learning` là LMS PHP procedural gắn cứng với cấu trúc khóa học/trắc nghiệm và đổi thuật ngữ bằng `strtr()` (`edition.php`). Ép `prog_eval_nhan` chạy trên PHP đó sẽ mất Sandbox Python/AST, telemetry server-side và cấu trúc multi-tenant.
- **Nguyên tắc:** Chỉ chắt lọc **nghiệp vụ, công thức, cấu trúc dữ liệu và UX** (như Micro Check-in, Care Board, Behavioral Grid, Report AI + Rules fallback) để viết lại sạch sẽ bằng Python/FastAPI/SQLAlchemy.

## 3. SQLite & Timezone trong môi trường test vs production
- **Bài học:** SQLite trả về `DateTime` ở dạng naive (không có `tzinfo`), trong khi `config.utcnow()` có thể trả về aware UTC datetime. Phép trừ `now - created_at` sẽ ném `TypeError: can't subtract offset-naive and offset-aware datetimes`.
- **Cách khắc phục:** Luôn chuẩn hóa qua helper `_naive_utc(dt)` (như đã làm trong `packages/eval_engine/student_care.py`) trước khi tính khoảng cách thời gian.

## 4. Không bao giờ chạy test trực tiếp trên `prog_eval_production.db`
- **Nguyên tắc:** Mọi file test mới phải `import _prog_eval_test_env as env` ở dòng đầu tiên trước khi import `database` hay `run_prog_eval_app` để trỏ vào SQLite tạm trong `%TEMP%`.

## 5. Bảo toàn tách biệt điểm AI và điểm Giảng viên (HITL)
- **Nguyên tắc:** Điểm AI (`Submission.rubric_scores`) không bao giờ bị ghi đè khi giảng viên chấm. Mọi thẩm định của giảng viên/người chấm độc lập phải lưu vào `RubricReview` để giữ nguyên tính toàn vẹn cho tính Inter-rater Kappa.

## 6. Môi trường Windows PowerShell 5.1
- **Lưu ý:** Không dùng `rg` (ripgrep chưa cài sẵn) hay `&&` trong PowerShell 5.1; dùng `Select-String` và `;` khi chạy lệnh kiểm tra.
