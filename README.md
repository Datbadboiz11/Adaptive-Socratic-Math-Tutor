# Adaptive Socratic Math Tutor — Mở

Trợ lý học Toán bằng câu hỏi gợi mở, thuộc đề tài **VIN-02: Nghiên cứu và xây dựng trợ lý AI dạy học Toán theo phương pháp Socratic thích ứng sử dụng AI Agent**.

Xem [cấu trúc thư mục](docs/development/project-structure.md) và [mục lục tài liệu](docs/README.md). PRD nằm tại `docs/product/prd.md`; kế hoạch tổng nằm tại `docs/planning/project-plan.md`.

## Trạng thái hiện tại

Web chạy đủ luồng học với dữ liệu thật:

- **Đăng nhập** cho học sinh và giáo viên. Giáo viên tạo tài khoản học sinh, khóa hoặc đặt lại mật khẩu, theo dõi mức nắm vững và lỗi sai của từng học sinh. Xem [tài khoản](docs/implementation/web/accounts.v1.md).
- **40 concept lớp 6–11**, 240 bài đã duyệt, nhóm theo lớp. Bộ chấm SymPy kiểm từng bước; BKT cập nhật mức nắm vững.
- **Agent LLM** (LangGraph, gate, Rule-policy khi model lỗi) chọn cách hỗ trợ: hỏi chẩn đoán, gợi ý mức 1–4, ôn concept nền theo Knowledge Graph rồi quay lại bài. Xem [Agent trên web](docs/implementation/agent/web-runtime.v1.md).
- **RAG** trên kho nội dung đã duyệt (PostgreSQL + pgvector); câu trả lời qua verifier chống lộ đáp án. Xem [sinh câu phản hồi](docs/implementation/generation/response-generation.v1.md).

Kết quả đánh giá: [ablation và bộ test](docs/implementation/evaluation/ablation-runner.v1.md), [chấm rubric Socratic](docs/implementation/evaluation/rating-workflow.v1.md), [BKT](docs/research/data/bkt-dev-v1.md).

Giới hạn: chấm rubric và gán nhãn do người trong nhóm làm; tham số BKT chưa hiệu chỉnh trên học sinh Việt Nam; mỗi lượt có Agent mất khoảng 7–15 giây. Thư mục `design/` là prototype cũ, chỉ mô phỏng giao diện.

## Chạy ứng dụng

Bật Docker Desktop, rồi từ thư mục gốc repo:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build -d --wait
```

Mở <http://localhost:3000/login>. Service `init` tự migration và seed. Khi `DEMO_MODE=true` có sẵn tài khoản:

| Vai trò | Tên đăng nhập | Mật khẩu |
|---|---|---|
| Giáo viên | `giaovien` | `giaovien123` |
| Học sinh | `minhanh`, `giahuy` | `hocsinh123` |

Tạo tài khoản giáo viên thật (lệnh hỏi mật khẩu hai lần):

```powershell
docker compose run --rm -it init python -m app.manage create-teacher --username co.lan --name "Nguyễn Thị Lan"
```

Mặc định `LLM_ENABLED=false`: không gọi model trả phí, Agent dùng Rule-policy, câu trả lời lấy từ template và nội dung đã duyệt. Muốn dùng Agent LLM thì đặt `LLM_ENABLED=true` và điền `OPENAI_API_KEY` trong `.env`, rồi chạy lại lệnh trên. Các biến khác có chú thích trong [.env.example](.env.example). RAG ngữ nghĩa, Neo4j, chạy test với DB và lỗi thường gặp: xem [hướng dẫn Docker](DOCKER_GUIDE.md).

## Xem prototype cũ

Prototype trong `design/` không cần backend: mở `design/index.html` bằng Chrome hoặc Edge, hoặc chạy:

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory design
```

Truy cập <http://127.0.0.1:8765>. Chi tiết ở [hướng dẫn thiết kế](design/README.md). Đây là kịch bản kiểm thử UI, không phải bằng chứng chấm Toán hay LLM chạy thật.

## Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [Brief](docs/product/brief.md) | Bài toán, phạm vi và giá trị nghiên cứu |
| [PRD](docs/product/prd.md) | Yêu cầu chức năng, dữ liệu và nghiệm thu |
| [Kế hoạch đồ án](docs/planning/project-plan.md) | Lộ trình đầy đủ và thực nghiệm |
| [Kế hoạch phần tiếp theo](docs/planning/mvp/README.md) | 6 phần triển khai và bàn giao MVP G2 |
| [Bàn giao Phần 1](docs/implementation/mvp/phase1/README.md) | Nội dung, hợp đồng dữ liệu, protocol và khung môi trường |
| [Bàn giao Phần 2](docs/implementation/mvp/phase2/README.md) | API/DB, chạy web, thứ tự đọc code và giới hạn |
| [Kiến trúc Phần 2](docs/implementation/mvp/phase2/ARCHITECTURE.md) | Sơ đồ thực tế, bảng DB, transaction và API |
| [Kiểm tra Phần 2](docs/implementation/mvp/phase2/TESTING.md) | Test tích hợp, trình duyệt, restart/DB outage và evidence |
| [Bàn giao Phần 3](docs/implementation/mvp/phase3/README.md) | Bộ chấm, BKT, LangGraph/OpenAI, cách thử và đọc code |
| [Kiến trúc Phần 3](docs/implementation/mvp/phase3/ARCHITECTURE.md) | Grammar, transaction, checkpoint, tham số và giới hạn model |
| [Kiểm tra Phần 3](docs/implementation/mvp/phase3/TESTING.md) | Hồi quy Toán/BKT, phục hồi và evidence OpenAI thật |
| [Bàn giao Phần 4](docs/implementation/mvp/phase4/README.md) | Giao diện tích hợp, chủ đề, nháp, lỗi mạng và cách chạy build mới |
| [Bằng chứng Phần 5](docs/implementation/mvp/phase5/README.md) | Kết quả API/DB và trạng thái nghiệm thu manual |
| [Hướng dẫn Docker](DOCKER_GUIDE.md) | Cài đặt, các cách chạy, tài khoản demo và lỗi thường gặp |
| [Tài khoản](docs/implementation/web/accounts.v1.md) | Đăng nhập, vai trò, trang giáo viên |
| [Agent trên web](docs/implementation/agent/web-runtime.v1.md) | Agent trong lượt gia sư, ôn concept nền, kết quả chạy thật |
| [Knowledge Graph](docs/implementation/agent/knowledge-graph.v1.md) | 40 concept, 68 cạnh prerequisite, Neo4j |
| [Sinh câu phản hồi](docs/implementation/generation/response-generation.v1.md) | Template, prompt, verifier và các kiểm tra |
| [Ablation](docs/implementation/evaluation/ablation-runner.v1.md) | Các cấu hình so sánh và kết quả trên bộ test |
| [Chấm rubric](docs/implementation/evaluation/rating-workflow.v1.md) | Quy trình chấm ẩn cấu hình và kết quả |
| [Đặc tả thiết kế](design/DESIGN_SPEC.md) | Màu sắc, bố cục, component và trạng thái |
| [UI flow](design/USER_FLOWS.md) | Luồng sử dụng và ngoại lệ |
| [Quy trình đóng góp](CONTRIBUTING.md) | Nhánh, PR và review |
| [Thiết lập repository](docs/development/repository-setup.md) | Cấu hình và những việc cần quản lý trên GitHub |

## Kiểm tra

Kiểm tra tài liệu và link, không cần thư viện ngoài:

```powershell
python scripts/checks/check_repository.py
```

Toàn bộ test Python (cài `backend/requirements-dev.txt` và `research/requirements.txt` trước). Test cần PostgreSQL chỉ chạy khi có `RUN_DB_TESTS=1`; cách bật DB xem [hướng dẫn Docker](DOCKER_GUIDE.md) mục 4.4:

```powershell
python scripts/checks/check_current_release.py
```

Frontend:

```powershell
cd frontend; npm ci; npm test; npm run typecheck; npm run build
```

GitHub Actions chạy các bước trên với PostgreSQL thật và không gọi model trả phí. Test kỹ thuật không chứng minh chất lượng dự đoán của BKT hay hiệu quả học tập.

## Dữ liệu và thông tin nhạy cảm

`data/` không được đưa lên Git vì chứa dataset tải riêng và bản ghi đã xử lý. Các bộ dữ liệu bên ngoài cần tuân thủ điều kiện truy cập/sử dụng. API keys, `.env`, môi trường ảo và file DB cục bộ cũng được bỏ qua.

Đã có [audit và pipeline ASSISTments 2017](docs/research/data/README.md), [protocol observation](docs/research/data/observation-protocol.md) và [BKT baseline dev](docs/research/data/bkt-dev-v1.md). Cách chạy tái lập ở [runbook](docs/research/data/RUNBOOK.md). Ánh xạ skill sang chương trình Việt Nam là khởi tạo best-effort, chưa hiệu chỉnh trên học sinh Việt Nam.

Nội dung phục vụ hiện hành là [40 pack đã duyệt](content/kb/team-approved-v1/manifest.json) (240 bài, 120 ví dụ, 280 đoạn KB). Cách đồng bộ KB ở [content/kb](content/kb/README.md).

Chưa chọn giấy phép phân phối mã nguồn; không tự áp một giấy phép cho dataset bên ngoài. Nhóm sẽ quyết định giấy phép phù hợp sau.
