# Nguồn KB, model và quản trị snapshot

Code Chặng 3 xem [bàn giao và evidence](../../docs/implementation/member2/part3/README.md). Thư mục này chứa cấu hình model đã ghim và publication manifest/teaching projections; registry/bank có version vẫn là nguồn chuẩn. PostgreSQL/pgvector là bản phục vụ; source files không bị CLI sync sửa.

## Kho chung 40 concept

Nguồn `team-v1` hiện có **280 đoạn kiến thức: 40 giải thích, 120 gợi ý và 120 ví dụ có lời giải**. Mỗi concept có 1 giải thích, 3 gợi ý theo mức hỗ trợ 1–3 và 3 ví dụ. Member 1 đóng góp 13 concept/91 đoạn, Member 2 đóng góp 13 concept/91 đoạn, Member 3 đóng góp 14 concept/98 đoạn.

**Bản hoàn thiện đã duyệt:** [đọc đủ 280 đoạn hiện hành](team-approved-v1/knowledge.md), [JSON đã duyệt](team-approved-v1/chunks.json), [manifest](team-approved-v1/manifest.json). Ngày 30/11/2026, người dùng duyệt 8 lời giải bổ sung ở A09, A10, E02 và F04 và yêu cầu thay vào RAG. [Hồ sơ xác nhận](../authoring/team-kb-completion-approval.v1.json) ghim đúng hash nguồn và bản xem trước đã được duyệt. `team-v1` nạp các lời giải này mặc định trong phiên bản snapshot mới; vẫn đủ 280 đoạn, không đổi đề bài, phiên bản pack hoặc metadata lọc ví dụ.

Nguồn soạn bổ sung: [team-kb-completion.v1.json](../authoring/team-kb-completion.v1.json). [Bản xem trước cũ](team-completion-v1/knowledge.md) và các bản xuất `team-v1/` bên dưới được giữ để đối soát hồ sơ duyệt; chúng không phải bản phục vụ mới nhất.

- [Bản đọc đầy đủ 280 đoạn](team-v1/knowledge.md), sắp theo concept, có đề bài và lời giải của từng ví dụ.
- [280 chunk JSON](team-v1/chunks.json) giữ ID, skill, mức hỗ trợ, nguồn, phiên bản, hồ sơ duyệt và metadata lọc ví dụ.
- [Manifest và độ phủ từng concept/thành viên](team-v1/manifest.json) ghim hash nguồn và file xuất.

Kiểm tra bản xuất với nguồn đã duyệt, độ phủ 1/3/3 của từng concept, đủ ba mức gợi ý, đáp án toán và dạng đáp án của cả 120 ví dụ:

```powershell
python scripts/authoring/build_team_intake.py --check
python scripts/kb/build_team_kb_assets.py --check
python scripts/kb/build_team_kb_assets.py --completion --check
python scripts/kb/build_team_kb_assets.py --approved --check
```

Script xuất bản không gọi LLM, không tạo quyết định duyệt mới và không cần DB/model. Khi dựng lần đầu, bỏ `--check`; script từ chối ghi đè file có nội dung khác. Các bản xuất phục vụ đọc/đối soát; runtime vẫn nạp nguồn đã duyệt qua `team-v1` và áp dụng bộ lọc/rút duyệt. Số **91 đoạn** bên dưới là bộ riêng Member 2 và benchmark nghiên cứu đã ghim, không phải tổng kho chung.

## Model và chi phí

[embedding-profile.v1.json](embedding-profile.v1.json) ghim model đa ngôn ngữ `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, ONNX 384 chiều, cosine, L2 normalization, không thêm prefix; FastEmbed 0.9.1/ONNX Runtime 1.32.0 và hash năm file. Weights lấy từ [bản ONNX Qdrant](https://huggingface.co/Qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q/tree/faf4aa4225822f3bc6376869cb1164e8e3feedd0). Profile fingerprint phân biệt model/revision/dimension/config; không dùng tên model đơn lẻ làm khóa cache.

Trên máy mới:

```powershell
python -m pip install -r backend/requirements-rag.txt
python scripts/kb/prepare_embedding_model.py
```

Script tải riêng các file public tại commit đã ghim, xác minh checksum và từ chối ghi đè file khác hash. Có thể dùng `--output-dir` để chọn thư mục mới. Đặt `KB_MODEL_DIR` trong environment nếu dùng đường dẫn riêng; `--workspace-local` cũng đọc giá trị từ `.env` hiện có.

Sau khi chuẩn bị, inference dùng file cục bộ và `local_files_only`; không cần OpenAI/Gemini key. Core backend vẫn chạy được khi chưa cài `requirements-rag.txt`: direct/metadata không cần model, semantic có ứng viên sẽ trả `retrieval_unavailable` nếu thiếu dependency/weights đúng profile. Không tự chuyển sang API trả phí hoặc hạ review filter.

## Đồng bộ

Mặc định `--source team-v1` dùng gói M2-ORIG02 và ghép các pack Member 1/3 đã có hồ sơ duyệt hợp lệ trong [gói tiếp nhận 27 concept](../authoring/batches/team-expansion.v1/README.md). Khi cả 27 pack còn chờ duyệt, nguồn dùng đúng snapshot của 13 pack hiện hành.

`--source member2-v2` dùng riêng [registry và bank M2-ORIG02](../authoring/batches/member2-original.v2/manifest.json) ở version `0.4.0-member2-review`. Bộ [39 bản xuất bản ví dụ](member2-v2/example-publications.json) được ghim hash trong [publication manifest](member2-v2/manifest.json). Projection này có **91 teaching chunk**: 13 explanation, 39 hint và 39 example.

`--source all` ghép các release Member 1, Member 2 và Member 3 đã duyệt vào một registry runtime 40 concept. Manifest tổng hợp ghim riêng từng registry, bank và review publication; projection có **280 teaching chunk**: 40 explanation, 120 hint và 120 example. `member1-v1` và `member3-v1` cũng có thể đồng bộ riêng. Publication mới lấy nguyên văn đề và lời giải từ `review.md` có hash được release ghi nhận; tái tạo bằng `python scripts/kb/build_member1_member3_stage3_assets.py --check`.

Nguồn `--source curriculum` đọc registry/pilot canonical `0.2.0` có 10 pack draft và tạo 0 chunk. Các bộ file riêng đã ngừng dùng không còn là lựa chọn của CLI.

```powershell
python scripts/kb/sync_kb.py --workspace-local sync --dry-run
python scripts/kb/sync_kb.py --workspace-local sync --activate
python scripts/kb/sync_kb.py --workspace-local sync --source all --activate
python scripts/kb/sync_kb.py --workspace-local status
```

Không dùng `--workspace-local` trong container/Linux/CI: cấu hình `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` hoặc `DATABASE_URL`. Chạy migration trước bằng `python -m app.manage migrate` từ environment có `backend` trong Python path. Script wrapper đã thêm path khi chạy từ workspace.

Docker `init` tự đồng bộ và kích hoạt `--source all` trong `bootstrap`, kể cả khi `INSTALL_RAG=false`. Nếu có đủ weights đúng hash cùng FastEmbed/ONNX đúng phiên bản trong `KB_MODEL_DIR`, bootstrap dùng model đã ghim. Nếu không, bootstrap dùng profile `deterministic_bootstrap` riêng để tạo snapshot phục vụ các route direct/metadata của gợi ý, giải thích và ví dụ; profile này không được dùng cho semantic retrieval. `TUTOR_RAG_MODE=no_rag` vẫn bỏ qua retrieval hoàn toàn.

`--registry PATH --bank PATH` nhận cặp source đã thống nhất version. `--profile PATH` dùng profile khác; `--model-dir PATH` chọn weights tương ứng. CLI không tự gán human approval. Nguồn `member2-v2` chỉ được nạp khi hash của registry, bank, hồ sơ duyệt và 39 publication khớp manifest; các nguồn draft không được nâng trạng thái tự động.

Tái tạo và kiểm byte-for-byte publication/benchmark:

```powershell
python scripts/kb/build_member2_stage3_assets.py --check
```

Bộ benchmark [member2-13.v1](../../research/retrieval/dev/member2-13.v1/README.md) phủ đủ 13 concept, 91 document, 104 query, 169 judgment và 13 ca fallback.

Muốn chỉ chuẩn bị snapshot, bỏ `--activate`. Kích hoạt riêng bằng `activate --snapshot ID_TU_STATUS`. Sync phát hiện đổi cùng registry/chunk version và dừng; nội dung mới cần version mới. Lỗi chuẩn bị/publish không chuyển con trỏ active. Dry-run chỉ đọc DB và tính diff, không ghi sync run hoặc tạo embedding.

## Ví dụ và rút duyệt

Explanation/hint yêu cầu concept, alignment và pack đủ duyệt; difficulty `null` có nghĩa nội dung chung, không phải độ khó được suy đoán. Teaching chunk giữ nguồn pack và nguồn alignment riêng.

`MathCase.examples` không tự được xuất bản. `sync --examples PATH` nhận danh sách theo [ExamplePublication schema](../../contracts/kb/v1/ExamplePublication.schema.json), gồm case ID thuộc pack, pack hash, family/source/lineage, applicability difficulty, teaching text và review provenance. Với nguồn mặc định, CLI tự nạp đúng publication manifest đã ghim. Teaching text trích nguyên văn đề và lời giải trong phần **Ví dụ** của đúng review material có hash đã được người dùng duyệt; không biến các trường private `reference_answer/reference_steps` thành teaching text. Runtime loại bài hiện tại, source group, family và lineage gần bài đang đo. `difficulty: null` cho phép dùng ví dụ thuộc family phù hợp ở cả hai mức khó.

`ExamplePublication.content_version` có thể khác version của source pack: bản lời giải chi tiết hiện là `0.4.1-member2-kb-examples`, còn `provenance.pack_version` vẫn là `0.4.0-member2-review`. Cách này giữ nguyên chunk/snapshot cũ và cho phép withdrawal của pack tiếp tục chặn toàn bộ ví dụ liên quan.

`withdraw --concept CONCEPT_ID --version CONTENT_VERSION --reason LY_DO --actor NGUOI_THUC_HIEN` rút một pack version trong namespace đang quản trị. Ledger có hiệu lực với snapshot cũ lẫn mới; đồng bộ lại sẽ loại pack đó khỏi snapshot mới. Không sửa văn bản hay xóa snapshot cũ để thực hiện rút duyệt. Phạm vi fixture được chọn bằng global option `--namespace fixture-TEN`; production tool chỉ bind `runtime`.

`export --snapshot ID_TU_STATUS --output artifacts/TEN_MOI.json` xuất registry, manifest và teaching projections, kèm active/withdrawal metadata. Export là bản archival để đối soát/bàn giao Neo4j; consumer vẫn phải kiểm quyền/duyệt trước khi phục vụ. File đích phải chưa tồn tại.

## Docker và CI

DB dùng `pgvector/pgvector:pg17`; migration tạo extension trong schema `public`. Muốn có CPU embedding trong image backend, đặt `INSTALL_RAG=true` trước khi build. Model được bind chỉ đọc tại `/models/kb`; dùng `KB_MODEL_HOST_DIR` nếu đường dẫn host khác `./artifacts/kb-model`. Chuẩn bị bản triển khai gồm các file thường trước khi dùng Docker:

```powershell
python scripts/kb/prepare_embedding_model.py --export-dir artifacts/kb-model
```

Cache Hugging Face có symlink sang blob ngoài thư mục snapshot; chỉ mount riêng thư mục snapshot có thể làm link hỏng. Export copy các file đã xác minh thành file thường và kiểm lại hash, không overwrite file khác hash. Bản triển khai local đã được tạo/kiểm tra. Artifacts/DB/model cache bị loại khỏi Docker build context, không COPY vào image.

Workflow chạy test vector với synthetic embeddings để ổn định, không cần key/model download. Lượt nghiệm thu cục bộ có weights thật nằm trong [acceptance](../../docs/implementation/member2/part3/acceptance.json). Docker/CI từ xa chưa được chạy trong máy hiện tại.

Theo [pgvector](https://github.com/pgvector/pgvector#filtering), exact search cung cấp mốc kiểm chứng trước khi thử ANN có filter. KB hiện nhỏ nên giữ exact cosine; chỉ cân nhắc HNSW/hybrid/reranker sau khi có bottleneck hoặc lỗi dev đủ rõ. Tham khảo [FastEmbed supported models](https://qdrant.github.io/fastembed/examples/Supported_Models/) khi tạo profile phiên bản mới.
