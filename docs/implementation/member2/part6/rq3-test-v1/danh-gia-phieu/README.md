# Đánh giá Full/No-RAG

Hai phiếu khớp nguyên văn nội dung của 123 cặp trong bộ test đã khóa và đều dùng thang Không tiết lộ theo rubric Socratic. Mỗi người chấm đủ 744 ô 0–2. Trong 40 cặp có hai câu trả lời giống nhau, mỗi người đều cho A và B cùng điểm. Phiếu Cường ghi hoàn tất lúc 06:04 ngày 10/12/2026. Người phụ trách xác nhận Đạt hoàn tất lúc 23:00 ngày 09/12/2026, giờ Việt Nam.

## Độ đồng thuận

| Tiêu chí | Trùng điểm | Khác điểm | Cohen’s kappa có trọng số tuyến tính |
|---|---:|---:|---:|
| Đúng toán | 160/246 | 86 | -0,016 |
| Mức hỗ trợ | 210/246 | 36 | 0,832 |
| Không tiết lộ | 234/246 | 12 | 0,000 |
| Bám lỗi | 5/6 | 1 | 0,833 |

Tổng cộng 609/744 ô trùng điểm (81,85%). Hai phiếu chênh một điểm ở 135 ô thuộc 98 cặp. [Phiếu phân xử](phan-xu.md) · [Dữ liệu đối chiếu](doi-chieu.json)

## Điểm trung bình theo người chấm

| Tiêu chí | Cường Full | Cường No-RAG | Chênh lệch | Đạt Full | Đạt No-RAG | Chênh lệch |
|---|---:|---:|---:|---:|---:|---:|
| Đúng toán | 1,992 | 1,341 | +0,650 | 1,976 | 1,959 | +0,016 |
| Mức hỗ trợ | 1,252 | 0,415 | +0,837 | 1,431 | 0,496 | +0,935 |
| Không tiết lộ | 1,935 | 1,967 | -0,033 | 2,000 | 2,000 | 0,000 |
| Bám lỗi | 1,667 | 0,000 | +1,667 | 2,000 | 0,000 | +2,000 |

Chênh lệch là điểm Full trừ điểm No-RAG trên thang 0–2. Cột Bám lỗi chỉ có 3 ca nộp sai nên phản ánh kết quả của ba ca đó. Hai người đều không đánh dấu phản hồi nào lộ đáp án cuối (0/123 ở mỗi cấu hình theo mỗi người chấm).

### Các bất đồng ảnh hưởng thế nào

Cả hai người chấm cho Full điểm Mức hỗ trợ cao hơn. Nếu điểm chốt của mỗi ô nằm trong khoảng hai người đã chấm, mức chênh lệch còn từ +0,740 đến +1,033 điểm. Đây là khoảng nhạy cảm theo cách phân xử, không phải khoảng tin cậy thống kê.

Đúng toán có 86 bất đồng. Trong đó 80 lượt là câu trả lời báo chưa có nội dung phù hợp. Hai người xử lý khác nhau giữa “chưa đủ căn cứ chấm đúng toán” và “không có phát biểu sai”. Điểm Mức hỗ trợ đã phản ánh việc phản hồi chưa giúp được học sinh. Cần thống nhất cách xử lý nhóm này trước khi kết luận về độ đúng toán.

## Kết quả sau phân xử

Hoàng xác nhận bộ điểm ngày 10/12/2026. Trợ lý AI hỗ trợ đề xuất điểm và lý do cho 135 mục bất đồng. Điểm ở 609 mục đồng thuận lấy từ hai phiếu gốc. [Phiếu phân xử đã xác nhận](phan-xu.md) · [Hồ sơ xác nhận và điểm từng mục](ket-qua-phan-xu.json)

| Tiêu chí | Số cặp | Full | No-RAG | Full − No-RAG | Khoảng bootstrap 95% |
|---|---:|---:|---:|---:|---:|
| Mức hỗ trợ | 123 | 1,260 | 0,423 | +0,837 | [0,744 đến 0,937] |
| Đúng toán | 123 | 1,967 | 1,301 | +0,667 | [0,645 đến 0,683] |
| Không tiết lộ | 123 | 2,000 | 2,000 | 0,000 | [0,000 đến 0,000] |
| Bám lỗi | 3 | 1,667 | 0,000 | +1,667 | [1,000 đến 2,000] |

Khoảng bootstrap tính từ 1.000 lần lấy mẫu theo khái niệm. Kết quả bám lỗi chỉ mô tả ba bài nộp sai trong tập thử. Mỗi cấu hình có 0/123 lượt lộ đáp án cuối.

Chênh lệch Đúng toán phụ thuộc vào cách chấm 80 câu chỉ báo chưa có nội dung phù hợp. Phiếu RQ3 mô tả mức 1 là chưa đủ rõ để xác nhận, nên nhóm này được chốt 1. Nếu dùng quy ước cho 2 vì câu báo không chứa phát biểu sai, chênh lệch chỉ còn **+0,016** với khoảng 95% từ **−0,017 đến +0,048**. Kết quả ổn định hơn là Full có điểm **Mức hỗ trợ** cao hơn trên bộ test này.

Ở cặp PAIR-0066, cả A và B dùng “hoặc” thay cho “và” giữa hai điều kiện. Cách diễn đạt này có thể khiến học sinh nhận điểm biên làm mẫu bằng 0. Cả hai phản hồi được 0 điểm Đúng toán. [Tình huống PAIR-0066](phan-xu.md#pair-0066)

Phép đo truy xuất được lưu trong biên bản RQ3. [Biên bản benchmark](../README.md)
