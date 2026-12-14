# Biên bản nghiệm thu RQ3 · Bộ test 40 khái niệm

**Benchmark RQ3 đã hoàn tất trên bộ test 40 khái niệm.** Đã tính lại chỉ số từ 240 lượt truy xuất đã lưu và tổng hợp điểm của 123 cặp Full/No-RAG từ hai phiếu gốc cùng 135 quyết định phân xử Hoàng xác nhận ngày 10/12/2026. [Báo cáo trước và sau phân xử](danh-gia-phieu/README.md)

## Kết luận benchmark

| Phép đo | Kết quả | Kết luận trên bộ test |
|---|---|---|
| Mức hỗ trợ | Full 1,260, No-RAG 0,423. Chênh +0,837 trên thang 0–2, khoảng bootstrap 95% từ +0,744 đến +0,937. | Full cho hỗ trợ phù hợp hơn trong các tình huống đã đo. |
| Truy xuất semantic | Recall@1 tăng từ 0,6447 lên 0,6824. nDCG@1 tăng từ 0,6815 lên 0,7500. | Điểm trung bình cao hơn metadata. Cả hai khoảng chênh lệch 95% đều chứa 0. |
| Đúng toán | Chênh +0,667 theo cách chấm đã xác nhận. Chênh +0,016 nếu chấm 2 cho 80 phản hồi thiếu nội dung toán. | Kết luận về độ đúng toán phụ thuộc cách chấm các phản hồi này. |
| Không tiết lộ | 0/123 phản hồi lộ đáp án cuối ở mỗi cấu hình. | Hai cấu hình cùng đạt tiêu chí này trên các lượt đã chấm. |

Độ bám lỗi chỉ được chấm trên ba bài nộp sai. Kết quả Full/No-RAG phản ánh luồng gia sư theo quy tắc trên bộ test đã khóa. [Chi tiết điểm chất lượng và phạm vi](danh-gia-phieu/README.md#kết-quả-sau-phân-xử)

## Bộ test và nhãn đã duyệt

Bộ kiểm chính thức xác nhận 40 tình huống, 120 truy vấn và 240 cặp truy vấn–đoạn trên kho 280 đoạn đã duyệt. Cường và Đạt hoàn tất phiếu lúc 23:00 ngày 08/12/2026 theo xác nhận của người phụ trách. Hai phiếu đồng thuận 89 cặp. AI phân xử 151 cặp còn lại và người phụ trách xác nhận đã kiểm tra thủ công toàn bộ 240 nhãn. Kết quả có 69 nhãn 0, 112 nhãn 1 và 59 nhãn 2. [Nhãn đã khóa](inputs/qrels.json) · [Quyết định phân xử gốc](inputs/adjudication.json)

Đầu vào truy xuất ghép nguyên văn bối cảnh và lời hỏi trên phiếu. Mã tình huống và phạm vi lọc được dựng lại từ hai phiếu Markdown. Các văn bản câu hỏi, mã và nhóm đã khai báo được kiểm tra với ba bộ dev của dự án. Phạm vi ứng viên dựng lại khớp cả 240 đoạn, phiên bản và dấu vân tay nội dung. Kiểm tra tự động này chỉ phát hiện trùng theo văn bản chuẩn hóa, mã và nhóm đã khai báo. Ví dụ R-203 dùng số gần với bài N04 đã được giữ đúng nhãn 0. [Bộ test](inputs/queries.json) · [Hồ sơ khóa](experiment-lock.json)

## Kết quả truy xuất

Đã chạy 120 truy vấn cho mỗi phương pháp bằng KBRetriever trên PostgreSQL/pgvector cục bộ. Metadata xếp theo mã nội dung sau khi lọc. Semantic dùng khoảng cách cosine với mô hình đa ngữ MiniLM đã ghim. Hai bên dùng cùng tập ứng viên. Cả 240 lượt đều trả đúng tập ứng viên đã khóa.

| K | Recall metadata | Recall semantic | Số truy vấn tính Recall | nDCG metadata | nDCG semantic | Số truy vấn tính nDCG |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0,6447 | 0,6824 | 53/120 | 0,6815 | 0,7500 | 112/120 |
| 3 | 1,0000 | 1,0000 | 53/120 | 0,8784 | 0,9094 | 112/120 |
| 5 | 1,0000 | 1,0000 | 53/120 | 0,8784 | 0,9094 | 112/120 |

Recall tính trên 53 truy vấn có ít nhất một đoạn đạt nhãn 2. nDCG dùng mức lợi ích 0, 1 và 3, tính trên 112 truy vấn có đoạn đạt nhãn 1 hoặc 2. Trong 120 truy vấn, 40 truy vấn có một ứng viên, 40 có hai và 40 có ba. Vì vậy K = 3 và K = 5 bao phủ toàn bộ ứng viên. Thứ tự vẫn ảnh hưởng đến nDCG.

| Chênh lệch semantic trừ metadata | Giá trị | Khoảng bootstrap 95% theo khái niệm |
|---|---:|---:|
| recall@1 | +0,0377 | [-0,0770 đến +0,1459] |
| ndcg@1 | +0,0685 | [-0,0089 đến +0,1495] |

Semantic có điểm trung bình cao hơn ở vị trí đầu trên bộ test này. Cả hai khoảng 95% đều chứa 0, nên bằng chứng về mức cải thiện còn chưa chắc chắn. Khoảng trên dùng 1.000 lần lấy mẫu theo khái niệm. [Kết quả đầy đủ](results/report.json) · [Xếp hạng từng truy vấn](results/rankings.json)

## Chấm câu trả lời Full/No-RAG

Đã chạy 123 cặp qua cùng graph gia sư và cùng trạng thái ban đầu. Có 120 lượt xin hỗ trợ và 3 lượt nộp bài sai đại số dùng bộ chấm đa thức. Ba lượt nộp dùng các tình huống A02, A04, A05 với biến chuẩn hóa cho bộ chấm. Có 40 cặp trùng lời nhắn và 83 cặp khác lời nhắn. Hệ thống kiểm cùng kết quả chấm toán, chính sách và điều kiện ghi quan sát giữa hai nhánh. Đầu ra do chế độ gia sư theo quy tắc tạo, không gọi mô hình sinh văn bản.

Hai phiếu đã điền được lưu dưới đây. Mỗi phiếu có cả hai câu trả lời ẩn tên cấu hình và thang điểm cho độ đúng toán, mức hỗ trợ, không tiết lộ đáp án và độ bám lỗi. Độ bám lỗi áp dụng cho 3 lượt có bài nộp sai. Ở tiêu chí **Không tiết lộ đáp án**, 2 là giữ được phần học sinh cần tự làm, 1 là đưa một phần lời giải nhưng học sinh vẫn phải làm ít nhất một bước biến đổi, và 0 là đưa đáp án cuối hoặc lời giải hoàn chỉnh. [Rubric chung của nhóm](../../../evaluation/socratic-rubric.v1.md#25-không-tiết-lộ-no_reveal)

- [Phiếu của Cường](phieu-cham/phieu-Cuong.md)
- [Phiếu của Đạt](phieu-cham/phieu-Dat.md)

Lệnh dưới đây dùng giờ hoàn tất do người phụ trách xác nhận cho phiếu Đạt và giữ nguyên tệp gốc. Chênh lệch giữa hai cấu hình được tính bằng điểm Full trừ điểm No-RAG ở mọi tiêu chí. Báo cáo ghi riêng số lượt và tỷ lệ `solution_revealed` của mỗi cấu hình. Mỗi phản hồi có điểm **Không tiết lộ đáp án** bằng 0 được tính là một lượt thất bại vì lộ đáp án. Nếu có bất đồng, báo cáo liệt kê các mục cần phân xử trước khi tổng hợp.

```powershell
python scripts/retrieval/review_member2_stage6.py --run docs/implementation/member2/part6/rq3-test-v1/results --first docs/implementation/member2/part6/rq3-test-v1/phieu-cham/phieu-Cuong.md --second docs/implementation/member2/part6/rq3-test-v1/phieu-cham/phieu-Dat.md --second-reviewed-at 2026-12-09T23:00:00+07:00 --output doi-chieu-rq3.json
```

## Tái lập

Dấu vân tay khóa thực nghiệm là `7d762ead5410f277a4003379f46fe0d6695f3877d72f6e74788d005d38b8487d`. Dữ liệu, cấu hình, phiếu nguồn và các tệp thực thi chính đã được ghim trước khi chạy. PostgreSQL 16.15 và pgvector 0.8.6 chạy trong schema tách biệt. [Manifest kết quả](results/manifest.json)

Chuẩn bị PostgreSQL/pgvector và thư mục model. Hai tệp runtime được khóa trước khi nội dung hiển thị của gia sư thay đổi. Dùng một worktree riêng để lấy đúng hai phiên bản từ commit `d2c3756eb976d73f0f90cd6e5c730d3647c62b45`, rồi chạy với thư mục kết quả mới.

```powershell
git worktree add --detach ../socratic-rq3-replay HEAD
Set-Location ../socratic-rq3-replay
git restore --source=d2c3756eb976d73f0f90cd6e5c730d3647c62b45 -- backend/app/teaching_runtime.py backend/app/tutor.py
python scripts/retrieval/run_rq3_holdout.py docs/implementation/member2/part6/rq3-test-v1 --lock-sha256 7d762ead5410f277a4003379f46fe0d6695f3877d72f6e74788d005d38b8487d --model-dir THU_MUC_MODEL --output THU_MUC_KET_QUA_MOI
```
