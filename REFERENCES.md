# TÀI LIỆU & MÃ NGUỒN THAM CHIẾU (REFERENCES) — ĐỀ TÀI NCS NGUYỄN TRỌNG NHÂN

## 1. Cấu hình Tenant & Dữ liệu Gốc trong Workspace
* **Thư mục Tenant:** `d:\detai\tenants\prog_eval_agent\`
  * **Rubric đánh giá năng lực lập trình:** [prog_rubrics.json](file:///d:/detai/tenants/prog_eval_agent/rubrics/prog_rubrics.json)
  * **Bộ quy tắc sư phạm chống lệ thuộc AI:** [pedagogical_rules.json](file:///d:/detai/tenants/prog_eval_agent/rules/pedagogical_rules.json)
  * **Prompt hệ thống cho AI Tác tử:** [agent_prompts.json](file:///d:/detai/tenants/prog_eval_agent/prompts/agent_prompts.json)

## 2. Nền tảng Core & Bộ Kiểm thử Tích hợp
* **Kiến trúc tổng quan Core:** [tong_quan_kien_truc_core.md](file:///d:/detai/core/tong_quan_kien_truc_core.md)
* **Domain Models & Repository:** [models.py](file:///d:/detai/packages/core_domain/models.py) | [repository.py](file:///d:/detai/packages/core_domain/repository.py)
* **Orchestrator & LLM Gateway:** [orchestrator.py](file:///d:/detai/packages/agent_orchestrator/orchestrator.py)
* **HITL Portal & SPSS Exporter:** [pip_manager.py](file:///d:/detai/packages/hitl_portal/pip_manager.py) | [research_exporter.py](file:///d:/detai/packages/hitl_portal/research_exporter.py)
* **Kiểm thử Tenant & Master:** [test_sprint1_tenants.py](file:///d:/detai/test_sprint1_tenants.py) | [test_master_all_tenants.py](file:///d:/detai/test_master_all_tenants.py)

## 3. Mã nguồn & Tài liệu Tham khảo Bổ sung (Tái sử dụng)
* **Hệ thống Web Python mẫu cùng kiến trúc (để nhân bản Web App & IDE):**
  * [run_adaptive_app.py](file:///d:/detai/adaptive_learning_9140111/run_adaptive_app.py)
  * [test_production_system.py](file:///d:/detai/adaptive_learning_9140111/test_production_system.py)
  * Tài liệu bàn giao mẫu: [HUONG_DAN_SU_DUNG_VA_BAN_GIAO_DE_TAI_9140111.html](file:///d:/detai/adaptive_learning_9140111/HUONG_DAN_SU_DUNG_VA_BAN_GIAO_DE_TAI_9140111.html)
* **Thuật toán Telemetry, Cảm xúc & Báo cáo cá nhân hóa (`_ref_edtech_source`):**
  * Phát hiện cảm xúc bối rối/nản chí từ thời gian làm bài & chuỗi sai: [affect.php](file:///d:/detai/_ref_edtech_source/01%20-%20Ma%20nguon/src/he-thong-hoc-tap-thich-ung/app/affect.php)
  * Mẫu xuất báo cáo học tập cá nhân hóa A4: [student_report.php](file:///d:/detai/_ref_edtech_source/01%20-%20Ma%20nguon/src/he-thong-hoc-tap-thich-ung/app/student_report.php) | [Bao-cao-hoc-tap-Tran-Gia-Bao.pdf](file:///d:/detai/adaptive_learning_9140111/Bao-cao-hoc-tap-Tran-Gia-Bao.pdf)
