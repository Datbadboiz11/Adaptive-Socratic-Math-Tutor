# Chặng 6 — Phép đo dev cho 13 concept Member 2

Runner dùng code retrieval và graph sản phẩm hiện hành, PostgreSQL/pgvector thử nghiệm trong schema riêng, model embedding CPU ghim file hash và runtime version. Không gọi API model, không tạo quan sát BKT hoặc ghi session học sinh.

## Dữ liệu và phép so

| Dữ liệu | Dùng để đo | Giới hạn |
|---|---|---|
| 104 query / 169 judgment của Chặng 3 | Recall/Hit/nDCG tại K=1/3/5; phân tích theo concept/purpose | Nhãn dev tất định, chưa phải human gold |
| 156 query của Chặng 5 | Scope, candidate count, fallback, cache và latency | 195 judgment chưa chấm; không tính điểm chất lượng |
| 104 cặp Full/No-RAG | Đầu ra từ cùng graph, cùng đề, bài làm và policy; chuẩn bị chấm ẩn tên cấu hình | 39 ca bài nộp sai và 65 yêu cầu hỗ trợ, đều từ authoring/dev; không phải held-out test |

Cả hai retriever dùng cùng bộ lọc production trước xếp hạng. Một lượt query-cache cold chạy sau khi model/corpus đã làm nóng; tiếp theo có hai lượt query-cache warm. Đảo thứ tự query và comparator bằng seed cố định. Wall time bao gồm ghi trace; thời gian core được lưu riêng. Các lượt warm chỉ thêm mẫu timing, không nhân số nhãn hoặc số query độc lập khi tổng hợp chất lượng.

Các query hỏi mơ hồ/ngoài scope của bộ 156 được giữ trong output với `executed: false`: route đã được soạn trước, runner không giả vờ đã đo độ chính xác classifier. Ca loại hết ví dụ vẫn gọi retriever và đo trả rỗng riêng. Query không có grade 2 có Recall/Hit N/A; nDCG dùng gain 0/1/3 và N/A nếu mọi grade đều 0. Không thay nhãn chưa biết bằng 0.

Khoảng tin cậy của chênh lệch semantic–metadata lấy mẫu bootstrap **theo toàn bộ concept**, giữ các paraphrase cùng nhóm; chỉ phân tích cold pass có nhãn. Đây là độ nhạy trên 13 concept dev, không suy rộng thành bằng chứng hiệu quả học tập.

## Chạy

```powershell
python scripts/retrieval/run_member2_stage6.py --audit-only
python scripts/dev/validation_runtime.py database
python scripts/retrieval/run_member2_stage6.py --workspace-local
```

Lệnh cuối cần dependencies RAG và weights đã chuẩn bị theo [runbook KB](../../../content/kb/README.md). Có thể chỉ định `--output` tới một thư mục mới. Runner từ chối đích có sẵn, đối chiếu hash đầu vào trước/sau, xóa schema thử nghiệm do chính nó tạo và kiểm tra trạng thái KB phục vụ trước/sau. Không xóa file hoặc thư mục.

Kết quả nằm trong `artifacts/stage6-validation/<run-id>/`: config/nguồn đã ghim, rankings thô, report JSON/Markdown, lỗi ranking, EXPLAIN ANALYZE/BUFFERS, trace retrieval, đầu ra cặp thô, packet ẩn tên cấu hình, key và hai mẫu chấm. Key và raw output dành cho người phân tích; không gửi kèm người chấm packet.

`retrieval-checkpoint.json` giữ dữ liệu retrieval ngay trước khi chạy cặp đầu ra. Nếu bước sau bị lỗi, checkpoint chỉ là dữ liệu trung gian, không phải một run đã hoàn tất. Run đầy đủ có `manifest.json` với hash của toàn bộ artifact. Khi đối chiếu kết quả chấm, chỉ bỏ qua `assessment_id` được tạo mới cho từng lần gọi; mọi facts chấm toán và policy vẫn phải khớp.

Sau khi hai người hoàn tất review ở hai bản làm việc riêng, chạy:

```powershell
python scripts/retrieval/review_member2_stage6.py --run THU_MUC_KET_QUA --first REVIEW_A.json --second REVIEW_B.json --output artifacts/stage6-rating-comparison.json
```

Công cụ kiểm hash packet, rubric, danh tính, thời điểm, độ phủ và N/A. Khi còn bất đồng, báo cáo liệt kê các mục cần phân xử. Khi đồng thuận, báo cáo tính độ đồng thuận, kappa và khoảng tin cậy theo khái niệm. Với tiêu chí không tiết lộ đáp án, điểm 2 là không tiết lộ, điểm 1 là tiết lộ một phần và điểm 0 là đưa đáp án cuối hoặc lời giải hoàn chỉnh. Công cụ nhận diện rubric cũ của phiếu JSON dev để quy đổi điểm không tiết lộ sang thang này trước khi đối chiếu. Báo cáo lấy điểm Full trừ điểm No-RAG. [Rubric chung](../../../docs/implementation/evaluation/socratic-rubric.v1.md#25-không-tiết-lộ-no_reveal) · [Phiếu Markdown của bộ test RQ3](../../../docs/implementation/member2/part6/rq3-test-v1/README.md#chấm-câu-trả-lời-fullno-rag)

## Chạy đánh giá dev trên 40 concept

Bộ `team40-retrieval-dev-v1` dùng nguồn `team-v1`, 200 truy vấn tiếng Việt và cùng bộ lọc cho metadata và semantic. Mỗi concept có yêu cầu giải thích, hint mức 2, hint mức 3, lấy ví dụ khác họ bài và một ca loại hết ví dụ. Đích ví dụ luân phiên qua ba vị trí trong pack để giảm ảnh hưởng của thứ tự ID. Bộ xếp hạng ghi nhãn theo đích thiết kế để kiểm kỹ thuật. Hai phiếu review trống dùng qrels chưa chấm để người chấm đọc độc lập.

`--audit-only` kiểm độ phủ và scope bằng dữ liệu repo. Lượt đo thật cần PostgreSQL/pgvector qua biến môi trường kết nối, dependencies RAG và thư mục model đã đối chiếu hash. Script tạo schema thử nghiệm riêng và ghi kết quả vào thư mục mới.

```powershell
python scripts/retrieval/run_team40_dev.py --audit-only
python scripts/retrieval/run_team40_dev.py --model-dir THU_MUC_MODEL --output THU_MUC_KET_QUA_MOI
```

Lượt đo ghi Recall/Hit/nDCG, p95 retrieval, ca trả rỗng, kiểm lấy theo ID và bảng theo từng concept. Chất lượng phản hồi và RQ3 chính thức cần lần đánh giá riêng trên tập test mới. [Kết quả 40 concept](../../../docs/implementation/member2/part6/team40-dev-2026-12-01/report.md)

## Gán nhãn và chấm cặp bằng API

Runner chấm 320 mục relevance và 160 cặp Full/No-RAG phủ 40 concept. Phản hồi lấy từ luồng KB có kiểm soát với cùng bộ chấm và policy, ghim snapshot của lượt đo 40 concept. Dữ liệu gửi đi gồm nội dung KB được duyệt, đề và đáp án đối chiếu của ca tổng hợp, bài làm mẫu và phản hồi ẩn A/B. Cặp có hai phản hồi giống nhau được chấm một lần. [Hồ sơ cặp](../../../docs/implementation/member2/part6/team40-pairs-dev-2026-12-01/report.json)

Tạo `.env` cục bộ theo `.env.example` hoặc cấu hình biến môi trường. Với OpenAI, đặt `OPENAI_API_KEY` và tùy chọn `OPENAI_MODEL`. Với Gemini, đặt `GEMINI_API_KEY` và `GEMINI_MODEL`. Dòng đầu kiểm dữ liệu và in số lời gọi dự kiến. Chọn một trong hai lệnh có `--run` để chấm thật.

```powershell
python scripts/retrieval/run_team40_ai_judge.py
python scripts/retrieval/run_team40_ai_judge.py --provider openai --run
python scripts/retrieval/run_team40_ai_judge.py --provider gemini --run
```

Mặc định chia 8 trường hợp mỗi lô, tối đa 40 lời gọi cho lượt này. Có thể thêm `--delay` để giãn nhịp gọi. Khi gián đoạn, chạy lại cùng lệnh với cùng model và batch size để tiếp tục từ lô chưa lưu. Dùng `--output` khác cho một lượt chấm mới. Báo cáo, nhãn và điểm cặp đã ánh xạ A/B về cấu hình nghiên cứu nằm trong `artifacts/rq3-team40-ai-judge/result/`. Chúng ghi nguồn AI, model và trạng thái dev. Phần đánh giá người chấm cho RQ3 chính thức có hồ sơ riêng.

## Kiểm bộ đầu vào RQ3 chính thức

Chuẩn bị một thư mục test mới. Dùng `member2-v2` cho phạm vi 13 concept hoặc `team-v1` cho danh mục 40. Mô tả mỗi query theo cấu trúc Chặng 5, dùng `split: "test"` và khai báo nhóm ý định, bài đang làm, họ bài, nguồn, lineage và phạm vi truy xuất. Biên soạn từ tình huống mới. Công cụ kiểm các ID, văn bản chuẩn hóa và nhóm được khai báo. Người rà dữ liệu kiểm các query diễn đạt lại và các quan hệ nguồn chưa được gắn ID. [Cấu trúc query Chặng 5](../stage5/member2-13.v1/queries.json)

| Tệp | Nội dung cần khóa |
|---|---|
| `corpus.json` | `snapshot_id`, `content_version`, `documents`. Dùng kết quả `approved_corpus(source)` từ `scripts/retrieval/check_rq3_formal_inputs.py` để lấy đúng projection và embedding profile ID. |
| `queries.json`, `qrels.json` | Dùng `make_workset(corpus, queries)` trong `research/retrieval/dataset.py` để điền tập ứng viên được phép. Mỗi query thực thi retrieval cần đủ scope của runtime và `top_k` bằng cutoff lớn nhất. Sau review, `qrels.json` chứa nhãn 0/1/2 và version/hash chính xác cho mỗi ứng viên. Các ca trả rỗng/làm rõ/ngoài phạm vi được ghi bằng route của query. |
| `review-A.json`, `review-B.json` | Dùng `review_template` trong cùng module để tạo hai phiếu chấm đủ query. Hai người chấm độc lập điền dữ liệu và dùng cùng hash `corpus.json` và `queries.json`. |
| `adjudication.json` | Khi có bất đồng, ghi `reviewer` và `resolutions`. Mỗi dòng có `query_id`, `content_id`, `relevance` và `reason`. Giữ nguyên hai phiếu chấm ban đầu. |
| `config.json` | `snapshot_id`, `embedding_profile_id`, `methods` là `["metadata", "semantic"]`, `response_variants` là `["full", "no_rag"]`, `cutoffs`, `relevance_threshold` là `2`, `ndcg_gain_by_grade` là `{"0": 0, "1": 1, "2": 3}`, `policy_version`, `model_id`, `prompt_version`. |
| `manifest.json` | `protocol_version` là `rq3-formal-retrieval-1.0.0`. Ghi `dataset_id`, `corpus_source`, `files_sha256` của các tệp trên và `dev_queries_sha256` cho các bộ query dev đã lưu, cùng các bộ bổ sung đã dùng để tinh chỉnh nếu có. Các đường dẫn bộ dev tính từ repo root. [Danh sách nguồn dev](../../../scripts/retrieval/check_rq3_formal_inputs.py) |

Ghi hash `manifest.json` vào hồ sơ khóa test trước khi chạy. Truyền lại giá trị đã lưu khi đối soát.

```powershell
(Get-FileHash -Algorithm SHA256 DUONG_DAN_TEST/manifest.json).Hash.ToLowerInvariant()
python scripts/retrieval/check_rq3_formal_inputs.py DUONG_DAN_TEST --manifest-sha256 HASH_DA_KHOA
```

Kết quả `frozen_retrieval_inputs_validated` xác nhận bộ đầu vào đủ điều kiện kỹ thuật trên revision đã ghim. Công cụ đọc file local và kiểm projection, dùng cùng bộ lọc/nhãn với runner dev. Kết quả RQ3 cần lần chạy riêng và chấm cặp Full/No-RAG. Các ca kiểm thử minh họa bundle hợp lệ và dữ liệu bị từ chối. [Fixture kiểm thử](../../../tests/test_rq3_formal_inputs.py)

## Cách dùng kết quả

- Giữ direct lookup cho hint/explanation có ID đã biết; các probe ID được báo riêng và không làm tăng điểm semantic.
- Production hiện dùng direct cho hint/explanation và metadata cho ví dụ. Đo semantic trên query không chứng minh hint thực tế đã tốt hơn; cần chấm các cặp đầu ra riêng.
- No-RAG vẫn dùng thang hint đã duyệt trong baseline. Hint giống nhau là kết quả hợp lệ; không sửa baseline để làm nổi bật Full.
- Nhãn review cặp để trống. Ẩn tên cấu hình/đảo A–B không ngăn người chấm suy đoán cấu hình từ nội dung. Chưa có human ratings thì không báo thắng/thua về toán, bám lỗi hay tiết lộ.
- Chỉ thêm hybrid/ANN/reranker nếu phân tích lỗi, candidate count và query plan chứng minh cần. K=5 thường phủ hết KB nhỏ; xem K=1/3 để đánh giá ranking.
- p95 retrieval tuần tự không thay thế p95 toàn lượt gia sư, browser hoặc thử tải đồng thời. Chưa có test độc lập và nhãn được xác nhận thì kết quả vẫn là dev.

Tham số được ghim trong [config v1](member2-13.config.v1.json). [Bàn giao Chặng 6](../../../docs/implementation/member2/part6/README.md) giữ kết quả local và các phần còn mở.
