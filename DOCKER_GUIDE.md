# Hướng dẫn Cài đặt & Sử dụng Docker — Nhóm VIN-02 (Member 1, 2, 3)

Tài liệu này hướng dẫn thống nhất cách cài đặt, cấu hình, chạy và xử lý lỗi Docker cho cả nhóm (Member 1, Member 2, Member 3) dựa trên [compose.yaml](compose.yaml), [.env.example](.env.example), [backend/Dockerfile](backend/Dockerfile) và [frontend/Dockerfile](frontend/Dockerfile).

---

## 1. Cài đặt Docker lần đầu

### Windows (khuyến nghị)
1. Bật **WSL 2** (chạy PowerShell với quyền Administrator nếu máy chưa có WSL 2):
   ```powershell
   wsl --install
   ```
   *(Khởi động lại máy nếu Windows yêu cầu).*
2. Tải và cài **Docker Desktop for Windows** từ trang chủ: <https://www.docker.com/products/docker-desktop/>.
3. Mở **Docker Desktop** → vào **Settings (biểu tượng bánh răng) → General** → đảm bảo đã tích **Use the WSL 2 based engine**.
4. Mở một cửa sổ **PowerShell thông thường** của Windows và kiểm tra:
   ```powershell
   docker --version
   docker compose version
   ```
   Cả hai lệnh đều phải in ra số phiên bản (không báo lỗi).

### macOS / Linux
- **macOS:** Cài **Docker Desktop for Mac** (chọn đúng bản Apple Silicon hoặc Intel), mở ứng dụng lên rồi kiểm tra `docker compose version`.
- **Linux (Ubuntu/Debian):** Cài Docker Engine kèm plugin Compose v2 (`docker-compose-plugin`), đảm bảo user hiện tại thuộc group `docker` và chạy được `docker compose version`.

---

## 2. Kiến trúc các service trong `compose.yaml`

Project dùng tên stack là `mo-tutor` gồm 5 service:

| Service | Image / Nguồn build | Port trên máy (`127.0.0.1`) | Vai trò |
|---|---|---|---|
| `db` | `pgvector/pgvector:pg17` | `5433` → `5432` | PostgreSQL 17 + extension `pgvector` (dữ liệu lưu bền vững trong volume `postgres_data`) |
| `init` | [backend/Dockerfile](backend/Dockerfile) | *(chạy 1 lần rồi dừng)* | Tự chạy `python -m app.manage bootstrap`: migration (`001`–`005`), seed 40 concept đã duyệt + BKT + sync KB snapshot (`40` concept / `280` chunks) |
| `backend` | [backend/Dockerfile](backend/Dockerfile) | `8000` → `8000` | FastAPI + Uvicorn (chờ `db` healthy và `init` chạy xong) |
| `frontend` | [frontend/Dockerfile](frontend/Dockerfile) | `3000` → `3000` | Next.js web app (gọi nội bộ sang `http://backend:8000`) |
| `neo4j` | `neo4j:5.26-community` *(profile `kg`)* | `7474` (Web), `7687` (Bolt) | Knowledge Graph tùy chọn cho Member 3 (volume `neo4j_data`), chỉ bật khi truyền `--profile kg` |

> **Quan trọng về `init` và dữ liệu KB:**<br>
> Service `init` tự động đồng bộ toàn bộ 40 concept / 280 chunk KB (`--source all`). Nếu máy chưa tải model embedding ONNX hoặc để `INSTALL_RAG=false`, `init` tự dùng `deterministic_bootstrap` để app chạy offline đầy đủ các route direct/metadata mà không cần cài thêm thư viện nặng hay API key. Chi tiết xem [content/kb/README.md](content/kb/README.md).

---

## 3. Chuẩn bị trước khi chạy lần đầu (Bắt buộc)

Mở PowerShell tại **thư mục gốc repo** (`Adaptive-Socratic-Math-Tutor`):

### Bước 1: Tạo file `.env`
```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```
> **Tuyệt đối không commit file `.env`** lên Git (đã được chặn trong [.gitignore](.gitignore)).

Ý nghĩa các biến quan trọng trong `.env` (tham chiếu [.env.example](.env.example)):

| Biến | Giá trị mặc định | Ghi chú |
|---|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_PORT` | `mo_tutor_dev`, `mo_dev`, `mo_local_dev_only`, `5433` | Nếu cổng `5433` bị trùng trên máy bạn, đổi sang cổng khác trong `.env` |
| `BACKEND_PORT`, `FRONTEND_PORT` | `8000`, `3000` | Cổng truy cập API và Web trên `localhost` |
| `DEMO_MODE`, `TUTOR_ENABLED` | `true`, `true` | Bật tài khoản demo (mục 4.1) và pipeline gia sư |
| `LLM_ENABLED` | `false` | Để `false` khi test/dev không tốn tiền API; bật `true` và điền `OPENAI_API_KEY` (hoặc `GEMINI_API_KEY` + `LLM_PROVIDER=gemini`) nếu test LLM thật |
| `TUTOR_RAG_MODE`, `INSTALL_RAG`, `KB_MODEL_HOST_DIR` | `full`, `false`, `./artifacts/kb-model` | Đổi `INSTALL_RAG=true` nếu muốn cài FastEmbed/ONNX thật vào Docker backend |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | `bolt://127.0.0.1:7687`, `neo4j`, `local-dev-only` | Dùng khi bật thêm service `neo4j` |

### Bước 2: Tạo thư mục bind mount cho model KB
[compose.yaml](compose.yaml) gắn (bind mount) thư mục `./artifacts/kb-model` vào `/models/kb` của container `init` và `backend`. Trên máy mới clone, thư mục này chưa tồn tại nên **cần tạo trước** (kể cả khi chưa tải model thật):

```powershell
New-Item -ItemType Directory -Force -Path artifacts/kb-model | Out-Null
```

---

## 4. Các cách chạy Docker theo từng nhu cầu

> **Luôn đảm bảo Docker Desktop đang mở** trước khi chạy các lệnh bên dưới.

### 4.1. Chạy đầy đủ cả Web + Backend + DB (Member 1, 2, 3 test sản phẩm)
```powershell
docker compose up --build -d --wait --wait-timeout 180
```
- Lần đầu tiên chạy sẽ mất vài phút để tải base image (`pgvector`, `python:3.12-slim`, `node:24-bookworm-slim`) và build.
- Kiểm tra hệ thống đã sẵn sàng:
  - Giao diện Web: <http://localhost:3000>
  - Kiểm tra Backend ready (kèm trạng thái kết nối DB): <http://localhost:8000/health/ready>
  - Tài liệu API (Swagger): <http://localhost:8000/docs>
- Đăng nhập tại <http://localhost:3000/login>. Khi `DEMO_MODE=true`, hệ thống tạo sẵn tài khoản demo:

  | Vai trò | Tên đăng nhập | Mật khẩu |
  |---|---|---|
  | Giáo viên | `giaovien` | `giaovien123` |
  | Học sinh | `minhanh`, `giahuy` | `hocsinh123` |

  Giáo viên tạo thêm tài khoản học sinh trên trang `/teacher`. Học sinh mới phải đổi mật khẩu tạm ở lần đăng nhập đầu.
- Tạo tài khoản giáo viên thật (không có trang tự đăng ký); lệnh hỏi mật khẩu hai lần:
  ```powershell
  docker compose run --rm -it init python -m app.manage create-teacher --username co.lan --name "Nguyễn Thị Lan"
  ```

### 4.2. Chạy với Semantic RAG & Embedding model thật (Member 2 / kiểm thử full RAG)
Nếu muốn chạy embedding ONNX đa ngôn ngữ thật trong container (thay vì `deterministic_bootstrap`):
1. Tải và kiểm checksum model về thư mục phẳng `artifacts/kb-model` (cần môi trường Python đã cài `backend/requirements-rag.txt` hoặc `huggingface_hub`):
   ```powershell
   .\.venv-1\Scripts\python.exe scripts/kb/prepare_embedding_model.py --export-dir artifacts/kb-model
   ```
2. Trong file `.env`, sửa:
   ```dotenv
   INSTALL_RAG=true
   TUTOR_RAG_MODE=full
   ```
3. Build lại và khởi động stack:
   ```powershell
   docker compose up --build -d --wait --wait-timeout 240
   ```
   *(Hoặc kiểm tra build image RAG giống CI: `docker build --build-arg INSTALL_RAG=true -f backend/Dockerfile -t mo-tutor-stage3:local .`)*

### 4.3. Bật thêm Neo4j cho Knowledge Graph (Member 3)
Service `neo4j` dùng profile `kg` để không làm nặng máy khi chưa cần:
1. Khởi động Neo4j:
   ```powershell
   docker compose --profile kg up -d --wait neo4j
   ```
2. Đồng bộ dữ liệu registry sang Neo4j và kiểm tra đối chiếu:
   ```powershell
   .\.venv-1\Scripts\python.exe scripts/dev/sync_kg_neo4j.py
   .\.venv-1\Scripts\python.exe scripts/dev/sync_kg_neo4j.py --verify-only
   ```
3. Truy cập Neo4j Browser tại <http://localhost:7474> (đăng nhập `neo4j` / mật khẩu `NEO4J_PASSWORD` trong `.env`, mặc định `local-dev-only`).
4. Khi tắt cả Neo4j lẫn stack chính, nhớ truyền `--profile kg` (ví dụ `docker compose --profile kg down`).

> *Lưu ý:* Nếu không bật `neo4j` (hoặc bỏ `NEO4J_URI`), [KGTool](backend/app/agent/kg_tool.py) tự động fallback sang đọc đồ thị trực tiếp từ file registry, không làm gián đoạn luồng dạy.

### 4.4. Chỉ bật DB để code & chạy test Python ở máy host (Member 1, 2, 3)
Khi đang sửa code backend/agent/research và muốn chạy `pytest` nhanh bằng Python ảo (`.venv-1` hoặc `.venv`) mà không cần rebuild container liên tục:
1. Chỉ khởi động PostgreSQL:
   ```powershell
   docker compose up -d --wait db
   ```
2. Chạy toàn bộ regression DB tests (tự đọc `.env`, dùng schema tạm cô lập theo UUID nên không làm hỏng dữ liệu demo):
   ```powershell
   .\.venv-1\Scripts\python.exe scripts/dev/test_phase3_local.py
   ```
3. Hoặc chạy lẻ một file DB test (nhớ bỏ `DATABASE_URL` để test dùng `PGHOST`/`PGPORT` kèm `PGOPTIONS` cô lập schema):
   ```powershell
   $env:PYTHONPATH = "backend"
   $env:PGHOST = "127.0.0.1"
   $env:PGPORT = "5433"
   $env:PGDATABASE = "mo_tutor_dev"
   $env:PGUSER = "mo_dev"
   $env:PGPASSWORD = "mo_local_dev_only"
   $env:RUN_DB_TESTS = "1"
   $env:DEMO_MODE = "true"
   Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue

   .\.venv-1\Scripts\python.exe -m pytest tests/test_phase3_db.py tests/test_progress.py tests/test_kb_db.py -v
   ```

---

## 5. Các lệnh Docker dùng hằng ngày

### Xem Docker images, containers và logs
- **Trên Docker Desktop:** mở app → xem tab **Images** (danh sách image) và tab **Containers** → bấm vào nhóm `mo-tutor` để xem trạng thái, cổng và log từng service.
- **Bằng dòng lệnh PowerShell:**
  ```powershell
  # Xem tất cả Docker images trên máy
  docker images

  # Xem riêng các image thuộc compose.yaml của dự án
  docker compose images

  # Xem trạng thái các container của dự án (kèm neo4j nếu đang dùng)
  docker compose --profile kg ps -a

  # Xem log realtime của backend hoặc init
  docker compose logs -f backend
  docker compose logs init
  ```

### Cập nhật sau khi `git pull` hoặc sửa code
Khi có thay đổi ở `backend/`, `frontend/`, `content/` hoặc `migrations/`:
```powershell
docker compose up --build -d --wait
```
*(Bắt buộc có `--build` thì container `backend` và `frontend` mới đóng gói code mới; nếu chỉ chạy `docker compose up -d`, Docker sẽ dùng lại image cũ).*

Nếu nghi ngờ cache build cũ bị kẹt:
```powershell
docker compose build --no-cache backend frontend
docker compose up -d --wait
```

### Tạm dừng, khởi động lại, hoặc xóa sạch dữ liệu làm lại từ đầu
```powershell
# Tạm dừng container nhưng GIỮ NGUYÊN dữ liệu DB và image
docker compose stop

# Khởi động lại các container đã dừng
docker compose start

# Xóa container & network của project (VẪN GIỮ volume postgres_data và neo4j_data)
docker compose --profile kg down

# Xóa container + XÓA SẠCH dữ liệu DB/Neo4j để migrate/seed lại từ trắng (CẨN THẬN!)
docker compose --profile kg down -v
```

### Chạy lệnh hoặc kiểm tra DB bên trong container
```powershell
# Mở shell PostgreSQL trực tiếp trong container db
docker compose exec db psql -U mo_dev -d mo_tutor_dev

# Chạy lệnh kiểm tra Python trong container backend
docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready').read().decode())"

# Xem file bên trong một image đã build (không cần container đang chạy)
docker run --rm --entrypoint ls mo-tutor-backend -la /app
```

---

## 6. Xem giao diện mới và chụp ảnh kiểm thử từ Docker

> Các file ảnh `.png` hiện có trong [design/previews/](design/previews) và [docs/implementation/mvp/phase3/evidence/](docs/implementation/mvp/phase3/evidence) là ảnh cũ. Muốn xem giao diện hiện tại từ Docker:

1. Build lại và chạy Docker:
   ```powershell
   docker compose up --build -d --wait
   ```
2. Mở trình duyệt vào **<http://localhost:3000>** để xem và kiểm tra trực tiếp.
3. Hoặc dùng Playwright tự động chụp ảnh mới vào `artifacts/browser-validation/`:
   ```powershell
   # Cài Playwright 1 lần nếu chưa có
   .\.venv-1\Scripts\python.exe -m pip install playwright
   $env:PLAYWRIGHT_BROWSERS_PATH = "artifacts/tooling/playwright"
   .\.venv-1\Scripts\python.exe -m playwright install chromium

   # Chụp ảnh test app đang chạy trên Docker cổng 3000 (cần DB chưa chạy lặp DEMO-STUDENT-01)
   .\.venv-1\Scripts\python.exe scripts/checks/check_member2_browser.py --url http://127.0.0.1:3000

   # Hoặc chạy bộ Stage 4 đầy đủ trên schema tách biệt (chỉ cần container db cổng 5433)
   .\.venv-1\Scripts\python.exe scripts/checks/check_stage4_browser.py
   ```
   Mở thư mục ảnh mới sinh:
   ```powershell
   explorer artifacts\browser-validation
   ```

---

## 7. Xử lý các lỗi thường gặp trên Windows

| Triệu chứng / Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| `open //./pipe/docker_engine: The system cannot find the file specified` | **Docker Desktop** chưa được mở hoặc WSL 2 engine chưa khởi động xong | Mở Docker Desktop, đợi biểu tượng cá voi góc dưới xanh ổn định rồi chạy lại |
| `bind source path does not exist: .../artifacts/kb-model` | Thư mục `./artifacts/kb-model` chưa có trên máy mới clone | Chạy `New-Item -ItemType Directory -Force -Path artifacts/kb-model` |
| `Copy .env.example to .env first` | Chưa tạo file `.env` | Chạy `Copy-Item .env.example .env` |
| Lỗi `BuildKit` khi build trên đường dẫn Windows có dấu tiếng Việt / ký tự đặc biệt | BuildKit/Bake trên Windows xử lý context path có dấu chưa ổn định | Chạy `$env:COMPOSE_BAKE='false'; $env:DOCKER_BUILDKIT='0'` trong PowerShell rồi chạy lại `docker compose up --build -d --wait` |
| `open C:\Users\<user>\.docker\config.json: Access is denied` hoặc `unknown command: docker compose` | Chạy từ terminal bị hạn chế quyền truy cập thư mục người dùng (ví dụ sandbox của agent) | Mở cửa sổ **PowerShell / Windows Terminal** bình thường trên Windows để chạy lệnh `docker` |
| `Bind for 127.0.0.1:5433 failed: port is already allocated` (hoặc cổng `3000`, `8000`, `7474`, `7687`) | Có dịch vụ khác trên máy đang dùng cổng đó | Đổi giá trị `POSTGRES_PORT`, `FRONTEND_PORT`, `BACKEND_PORT` tương ứng trong `.env` rồi chạy lại |
| `init` lỗi `Migration changed after application: ...` | File `.sql` đã chạy trước đó trong `backend/migrations/` bị sửa làm lệch SHA-256 checksum | Không sửa migration đã áp dụng; nếu đang ở DB dev cá nhân và muốn dựng lại sạch thì chạy `docker compose down -v` rồi `docker compose up --build -d --wait` |
| `init` lỗi khi chạy lần đầu trong lúc `db` vừa khởi động | Thi thoảng lần đầu `bootstrap` timeout hoặc đụng DB đang khởi tạo | Xem `docker compose logs init`, sau đó chạy lại `docker compose up -d --wait` |
