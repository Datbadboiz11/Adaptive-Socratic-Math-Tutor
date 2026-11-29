# Kiểm tra và evidence Phần 3

Kết quả đã lưu ngày 01/10/2026: [JUnit](evidence/tests.xml) ghi **72 test đạt, 0 lỗi, 0 bỏ qua**; [browser check](evidence/browser-check.json) ghi **6 kiểm tra đạt, 6 lượt tutor, 0 lỗi JavaScript**. Hành trình web tạo 5 lượt gửi bài, trong đó 1 lượt đúng độc lập, 2 bài đúng sau hỗ trợ, 1 lượt chưa xác minh và 1 observation hợp lệ. [Lượt OpenAI thật](evidence/live-openai.json) trả kết quả từ `gpt-4o-mini-2024-07-18`. Đây là các kết quả của lần chạy đã lưu, không thay thế kiểm thử lại sau thay đổi mã.

## Regression (không tốn API)

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pip install -r backend/requirements-dev.txt
docker compose up -d --wait db
.\.venv\Scripts\python.exe -X utf8 scripts/dev/test_phase3_local.py
.\.venv\Scripts\python.exe -X utf8 scripts/exports/export_contracts.py --check
.\.venv\Scripts\python.exe -X utf8 scripts/exports/export_phase3_openapi.py --check
.\.venv\Scripts\python.exe -X utf8 scripts/checks/check_repository.py --include-untracked
.\.venv\Scripts\python.exe -X utf8 scripts/checks/smoke_foundation.py
```

Runner ép `LLM_ENABLED=false`; test timeout dùng stub không thực hiện HTTP. DB tests dùng schema UUID riêng, xóa đúng schema test khi xong, giữ nguyên dữ liệu demo. CI dùng PostgreSQL 17 và kiểm tra OpenAPI Phần 3; OpenAPI Phần 2 giữ làm bản lịch sử.

| Nhóm | Các tình huống |
|---|---|
| Toán | Hai cách giải mỗi bài; bước sai đầu tiên; lỗi kéo theo; nghiệm sai đơn lẻ; phân số/thập phân; đảo hai vế; phương trình hằng; input mơ hồ/ngoài phạm vi; injection; giới hạn độ sâu/node; worker bị hủy; phương trình ngoài 6 fixture tác giả |
| BKT | Công thức tính tay; replay chuỗi; eligibility đúng thứ tự; không cập nhật từ partial/unclear/hint/repeat/near practice |
| Tích hợp | Atomic observation/history/state; rollback sau BKT; hai phiên cập nhật cùng skill; same-key retry; checkpoint phục hồi sau node model; budget/fallback; báo cáo đúng sau hỗ trợ |
| Kế thừa | Toàn bộ tests Phần 1 và storage-only của Phần 2 vẫn chạy |

## Một lượt OpenAI thật

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/checks/check_phase3_live.py --live-openai
```

Lệnh này **có thể tính phí API** và được tách khỏi CI/regression. Đọc key/model từ `.env`, tạo schema tổng hợp tạm, thực hiện một turn với tối đa 320 output token, rồi replay cùng request để đối chiếu. Không in key/token. Schema test được dọn trong `finally`; kết quả public được ghi trong [live-openai.json](evidence/live-openai.json).

Lượt đã kiểm chứng: `gpt-4o-mini-2024-07-18`, input 362 token, output 22 token (tổng 384). Bài `2(x-3)=10`, sai ở bước 1; phản hồi không đưa nghiệm và replay khớp kết quả đã lưu. Đây là bằng chứng kết nối và luồng, không phải benchmark lựa chọn model. Có một lượt thử trước đó không đạt assertion bước 1 khi chạy đồng thời nhiều kiểm tra; không có output đầy đủ để chẩn đoán chắc chắn và không dùng lượt đó làm bằng chứng đạt. Lượt chạy lại được lưu đầy đủ.

## Browser

Cần môi trường Python có Playwright/Chromium. Với Compose đã chạy:

```powershell
python scripts/checks/check_phase3_browser.py
```

Script dùng profile demo Gia Huy và giữ phiên test trong lịch sử. Nếu local bật OpenAI, tối đa 6 lượt của hành trình có thể gọi model. Kiểm tra draft/pause/reload; mất response sau commit; unclear; xin hint giữ nháp; sửa đúng sau hỗ trợ; bước sai phân phối; cách giải khác; report; 3 viewport. Không mở script Phase 2 với tutor mới rồi coi expectation “chưa chấm” là kết quả hiện tại.

## Evidence được sinh

- `docs/implementation/mvp/phase3/evidence/tests.xml`: pytest thật, số pass/fail/skipped.
- `docs/implementation/mvp/phase3/evidence/live-openai.json`: input, model/source/usage, assessment và response công khai của ca live; không chứa key.
- `docs/implementation/mvp/phase3/evidence/browser-check.json`: lượt API thật từ web, counters và lỗi JavaScript.
- `docs/implementation/mvp/phase3/evidence/tutor-1440.png`, `tutor-768.png`, `tutor-390.png`, `report-mobile.png`: ảnh thực tế sau chạy browser.

Các file chỉ được coi là đạt khi script tương ứng đã chạy thành công. Tests không thay thế review người có chuyên môn, dataset test độc lập, pilot học sinh hoặc manual evidence/commit cuối cùng ở Phần 5.

Đã xem ảnh [desktop](evidence/tutor-1440.png), [tablet](evidence/tutor-768.png), [mobile](evidence/tutor-390.png) và [báo cáo mobile](evidence/report-mobile.png). Các viewport không tràn ngang; nháp, nguồn phản hồi, mức gợi ý và báo cáo hiển thị. Đây là kiểm tra giao diện Phần 3, chưa thay thế nghiệm thu toàn bộ frontend Phần 4.

## Những vấn đề phát hiện trong lúc triển khai

- Docker Desktop ban đầu chưa chạy, nên lượt DB test đầu không kết nối được. Đã bật Docker và giữ nguyên volume.
- Giới hạn worker 1 giây khiến lượt browser đầu trả `cannot_verify`, không tạo observation. Đã nâng thời hạn tổng khởi động + xác minh lên 3 giây, vẫn hủy process nếu quá hạn; chưa cam kết SLA 1 giây.
- Khi chạy suite cùng lúc build Docker, một lượt worker hợp lệ vẫn không hoàn tất trong 3 giây. Giữ [JUnit của lượt đó](evidence/tests-during-build.xml) để đối chiếu, đã che token demo tạm. Vì vậy lần nghiệm thu cuối chạy sau build; bài chưa xác minh không bị coi là sai hoặc cập nhật BKT.


## TASK 3 — Xác minh Docker, PostgreSQL + pgvector và DB acceptance

Ngày chạy: 2026-11-29. Các lệnh chạy trên Windows PowerShell với Python `.venv-1` (Python 3.12). File `.env` đã tồn tại; chỉ đọc biến kết nối trong tiến trình, không ghi secret ra log. `docker compose config --quiet` hợp lệ. Lần chạy thường, `docker info` bị Windows từ chối quyền trên Docker named pipe; chạy lại trong ngữ cảnh có quyền truy cập Docker thành công (Docker Desktop 29.8.2, Linux engine). Không gặp pipe không tồn tại hoặc lỗi `C:\Users\DELL\.docker\config.json: Access is denied`, nên không cần thêm hướng dẫn troubleshooting cho hai lỗi đó vào README. Kiểm tra migration trước bootstrap không phát hiện checksum cũ của file `003_progress.sql` rỗng; không reset volume.

| Lệnh / kiểm tra | Kết quả thực tế |
|---|---|
| Kiểm tra `.env` và `docker compose config --quiet` | PASS; `.env` có sẵn, cấu hình Compose hợp lệ, không ghi secret vào báo cáo. |
| `docker info` | PASS khi chạy với quyền Docker; Docker Desktop 29.8.2, Linux engine. Lần chạy thường gặp `permission denied` trên Docker named pipe. |
| Kiểm tra migration ledger và checksum `003_progress.sql` | Không có migration cũ với checksum file rỗng; giữ nguyên volume, không chạy `down -v`. |
| `docker compose up -d --wait db` | PASS; PostgreSQL 17 + pgvector healthy. |
| `$env:PYTHONPATH = "backend"; .venv-1\Scripts\python.exe -m app.manage bootstrap` | PASS; áp dụng 6 migration; seed 6/6; BKT parameter rows 1; Member 2 seed 78. |
| `.venv-1\Scripts\python.exe scripts/dev/test_phase3_local.py` | PASS: 1,443 passed, 5 skipped, 0 failed (415.48 giây). |
| `.venv-1\Scripts\python.exe -m pytest tests/test_kb_db.py tests/test_progress.py -v` | PASS: 46 passed (15.09 giây). |
| `.venv-1\Scripts\python.exe scripts/checks/check_phase5_api.py` | PASS: 7 API/DB acceptance cases. |
| `docker compose up --build -d --wait` | PASS; backend, frontend và PostgreSQL đều healthy; init hoàn tất. Build có cảnh báo npm audit về 1 dependency critical. |
| `docker build --build-arg INSTALL_RAG=true -f backend/Dockerfile -t mo-tutor-stage3:local .` | PASS; image tạo thành công, ID `sha256:acf2eab62bd8583e3bfbb56cfedbcea81c46425fb88eaa32e63683b31b820a91` (754,996,381 bytes). |
| `GET /health/live` tại `http://127.0.0.1:8000` | PASS: HTTP 200, `status=ok`. |
| `GET /health/ready` tại `http://127.0.0.1:8000` | PASS: HTTP 200, `status=ready`, database connected. |
| `GET /api/v1/topics` trên container | PASS: HTTP 200, 14 chủ đề sau khi xác thực Bearer token demo. Không token trả HTTP 401 theo yêu cầu xác thực. Token thử nghiệm được xóa ngay sau kiểm tra. |

SHA-256 của source và evidence:

| Tệp / artifact | SHA-256 |
|---|---|
| `compose.yaml` | `5083842e72ea0ccd28ba35d20d24503e8ce7a0e30456997a0fb1bf76ba7c2f14` |
| `backend/Dockerfile` | `51d8875eb58396a9f1f85c7edc98ee172a2079c9e607570670df5b7ce9281e32` |
| `backend/app/manage.py` | `819fa8f6eb957609eac621c0dc5dbb531fac34b9467f031c78c3388c641670d9` |
| `backend/app/knowledge.py` | `0207d67dcbfbb405c459c55e09f5fa78e76fc572704ccbb949fb909d30e97821` |
| `backend/app/progress.py` | `40b55f27bf7214704de2a15dc91a5c9a755ed3ac949cbe29185a5def86a31acf` |
| `backend/app/tutor_service.py` | `9f87ad07d1546047914490966370c6c6f5fc97482f089776154049ee3ecd182a` |
| `backend/migrations/003_progress.sql` | `2f21a817a43d66a9de0e3dced136827024c128b9652926937fc5518e0486fad4` |
| `docs/implementation/mvp/phase3/evidence/tests.xml` | `cc681619e0fc71542e56f888cec4bd6187c865697f18d5c2b9f98d00d31d81d5` |
| `docs/implementation/mvp/phase5/api-checks.json` | `544894ed6153da9c895489cbee1740b8018b389317e7bb54a16061c3d696c799` |
| Người kiểm tra / chữ ký | |
