# Retrieval trên 40 concept — kết quả dev

Snapshot `KB-b4b1a28bd0c36a745b5fe065b3483f37ba5013628aa46151a927a3dde0ef2dec` gồm 280 đoạn đã duyệt. Bộ 200 truy vấn gồm 40 giải thích, 80 hint, 40 ví dụ và 40 ca loại hết ứng viên. Đích ví dụ luân phiên qua ba vị trí trong pack để giảm ảnh hưởng của thứ tự ID.

Đích theo thiết kế nhận grade 2. Ứng viên khác qua bộ lọc cùng mục đích nhận grade 1. Đây là nhãn dev tất định và các trường hợp chưa qua chấm độc lập.

| Cách lấy | Recall@1 | nDCG@1 | nDCG@3 | Recall@5 | Trả rỗng đúng | p95 retrieval (ms) |
|---|---:|---:|---:|---:|---:|---:|
| metadata | 0.3750 | 0.5833 | 0.8632 | 1.0000 | 40/40 | 97.94 |
| semantic | 0.6687 | 0.7792 | 0.9324 | 1.0000 | 40/40 | 163.17 |

| Mục đích | Số truy vấn có đích | Recall@1 metadata | Recall@1 semantic | nDCG@1 metadata | nDCG@1 semantic |
|---|---:|---:|---:|---:|---:|
| explanation | 40 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| hint | 80 | 0.0000 | 0.6000 | 0.3333 | 0.7333 |
| example | 40 | 0.5000 | 0.4750 | 0.6667 | 0.6500 |

Chênh lệch nDCG@1 semantic so với metadata là +0.1958. Khoảng bootstrap dev 95% theo 40 concept là [+0.1542, +0.2417].

Đã đối chiếu 80 lượt lấy ID trực tiếp. Các lượt này gọi embedding 0 lần và nằm ngoài bảng điểm semantic.

Latency đo tuần tự trên PostgreSQL/pgvector local có ghi trace. Model đã được nạp trước. Recall@5 đạt trần khi mỗi query có tối đa 3 ứng viên. Chất lượng hint còn cần test và chấm cặp độc lập.

Xem [JSON kết quả](report.json) để tra từng concept, [lỗi xếp hạng](ranking-errors.json) để rà các ca trượt và [manifest](manifest.json) để kiểm hash. Hai phiếu review trống dùng [qrels chưa chấm](qrels.unjudged.json).
