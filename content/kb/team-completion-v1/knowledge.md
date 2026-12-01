# Bản hoàn thiện 280 đoạn kiến thức — chờ duyệt 8 lời giải bổ sung

40 giải thích, 120 gợi ý và 120 ví dụ có lời giải; đã bổ sung các bước và kết luận cho 8 ví dụ.

Mỗi concept có 1 giải thích, 3 gợi ý tăng dần mức hỗ trợ và 3 ví dụ có lời giải.

272 đoạn giữ nguyên nội dung đã duyệt. 8 lời giải mới được kiểm tra đáp án bằng máy, chưa được con người duyệt và chưa thay thế bản đang phục vụ trong RAG. Các mục này có nhãn ngay dưới mã ví dụ. `chunks.json` là bản xem trước để duyệt.

Snapshot nguồn đã duyệt: `KB-1d1f8b46338958a59596e905ee289d022ce1f875ce1c306e296d4057bcacce2d`. Bản xem trước không có quyền xuất bản runtime.

## Danh mục

| Concept | Chủ đề | Phụ trách nội dung | Số đoạn |
|---|---|---|---:|
| N01 | Cộng trừ số có dấu | Member 1 | 7 |
| N02 | Nhân chia số có dấu | Member 2 | 7 |
| N03 | Thứ tự phép tính | Member 3 | 7 |
| N04 | Phân số tương đương và rút gọn | Member 1 | 7 |
| N05 | Quy đồng và so sánh phân số | Member 2 | 7 |
| N06 | Cộng trừ phân số | Member 3 | 7 |
| N07 | Nhân chia phân số | Member 1 | 7 |
| N08 | Chuyển đổi phân số–thập phân–phần trăm | Member 2 | 7 |
| N09 | Lũy thừa với số mũ nguyên | Member 3 | 7 |
| N10 | Căn bậc hai số học | Member 1 | 7 |
| A01 | Thay giá trị vào biểu thức | Member 2 | 7 |
| A02 | Tính phân phối | Member 3 | 7 |
| A03 | Thu gọn hạng tử đồng dạng | Member 1 | 7 |
| A04 | Nhân đơn thức và đa thức | Member 2 | 7 |
| A05 | Bình phương một tổng/hiệu | Member 3 | 7 |
| A06 | Hiệu hai bình phương | Member 1 | 7 |
| A07 | Phân tích nhân tử bằng đặt nhân tử chung | Member 2 | 7 |
| A08 | Phân tích nhân tử bằng hằng đẳng thức/nhóm | Member 3 | 7 |
| A09 | Rút gọn phân thức và điều kiện xác định | Member 1 | 7 |
| A10 | Cộng trừ nhân chia phân thức | Member 2 | 7 |
| E01 | Phép biến đổi tương đương và điều kiện | Member 3 | 7 |
| E02 | Phương trình bậc nhất một ẩn | Member 1 | 7 |
| E03 | Lập phương trình từ bài toán bằng lời | Member 2 | 7 |
| E04 | Phương trình tích | Member 3 | 7 |
| E05 | Phương trình chứa ẩn ở mẫu | Member 1 | 7 |
| E06 | Phương trình bậc hai và biệt thức | Member 2 | 7 |
| E07 | Hệ thức Viète cơ bản | Member 3 | 7 |
| E08 | Giải hệ bậc nhất bằng thế | Member 1 | 7 |
| E09 | Giải hệ bậc nhất bằng cộng đại số | Member 2 | 7 |
| E10 | Bất phương trình bậc nhất và quy tắc đổi chiều | Member 3 | 7 |
| F01 | Khái niệm hàm số và giá trị hàm | Member 1 | 7 |
| F02 | Tập xác định | Member 2 | 7 |
| F03 | Hệ số góc và giá trị ban đầu của hàm bậc nhất | Member 3 | 7 |
| F04 | Nghiệm và dấu hàm bậc nhất | Member 1 | 7 |
| F05 | Đỉnh và trục đối xứng của hàm bậc hai | Member 2 | 7 |
| F06 | Khoảng đồng biến/nghịch biến của hàm bậc hai | Member 3 | 7 |
| F07 | Dấu tam thức bậc hai và bất phương trình bậc hai | Member 1 | 7 |
| F08 | Hàm số mũ và quy tắc lũy thừa với điều kiện áp dụng | Member 2 | 7 |
| F09 | Logarit và quy tắc logarit | Member 3 | 7 |
| F10 | Phương trình mũ/logarit cơ bản | Member 3 | 7 |

## N01 — Cộng trừ số có dấu

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `N01-explanation`

Khi cộng các số nguyên cùng dấu, cộng giá trị tuyệt đối và giữ dấu chung. Khi khác dấu, lấy hiệu các giá trị tuyệt đối và giữ dấu của số có giá trị tuyệt đối lớn hơn. Trừ một số bằng cộng với số đối của nó.

### Gợi ý

**Mức 1** — `N01-hint-1`

Hai số đang cộng có cùng dấu hay khác dấu?

**Mức 2** — `N01-hint-2`

Nếu khác dấu, so sánh giá trị tuyệt đối trước khi chọn dấu kết quả.

**Mức 3** — `N01-hint-3`

Đổi phép trừ thành phép cộng số đối rồi áp dụng quy tắc dấu.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N01-M1-ORIG02-EX-01`

**Đề bài**

Tính −29+17.

**Lời giải**

Hai số khác dấu. Lấy 29−17=12 và giữ dấu âm vì 29 có giá trị tuyệt đối lớn hơn.

#### Ví dụ 2

Mã: `D-N01-M1-ORIG02-EX-02`

**Đề bài**

Tính −21−(−14).

**Lời giải**

Trừ một số âm bằng cộng số đối: −21−(−14)=−21+14=−7.

#### Ví dụ 3

Mã: `D-N01-M1-ORIG02-EX-03`

**Đề bài**

Tính −45+27.

**Lời giải**

Hai số −45 và 27 trái dấu. Hiệu giá trị tuyệt đối là 18; phía có giá trị tuyệt đối lớn mang dấu âm.

## N02 — Nhân chia số có dấu

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `N02-explanation`

Tách tính dấu khỏi tính giá trị tuyệt đối. Hai số cùng dấu cho tích hoặc thương dương, hai số trái dấu cho kết quả âm. Phép chia cần số chia khác 0.

### Gợi ý

**Mức 1** — `N02-hint-1`

Hai số tham gia phép tính có cùng dấu hay trái dấu?

**Mức 2** — `N02-hint-2`

Tạm bỏ dấu, tính với các giá trị tuyệt đối rồi xác định dấu.

**Mức 3** — `N02-hint-3`

Nếu có nhiều phép tính, em có thể ra dấu và giá trị cho từng kết quả trong ngoặc trước.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N02-M2-ORIG02-EX-01`

**Đề bài**

Tính (-16)*(-5) và giải thích dấu của tích.

**Lời giải**

Hai thừa số cùng âm nên tích dương. Nhân trị tuyệt đối 16 × 5 được 80.

#### Ví dụ 2

Mã: `D-N02-M2-ORIG02-EX-02`

**Đề bài**

Tính 126/(-9) và giải thích dấu của thương.

**Lời giải**

Số bị chia và số chia trái dấu nên thương âm. Chia 126 cho 9 được 14, vậy thương là −14.

#### Ví dụ 3

Mã: `D-N02-M2-ORIG02-EX-03`

**Đề bài**

Tính ((-36)/9)*(-8), nêu kết quả trong ngoặc trước.

**Lời giải**

Tính trong ngoặc trước. −36 chia 9 được −4. Sau đó nhân hai số âm −4 và −8 được 32.

## N03 — Thứ tự phép tính

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `N03-explanation`

Trong một biểu thức, phần trong ngoặc được tính trước. Sau đó làm nhân và chia, rồi mới đến cộng và trừ. Các phép tính cùng cấp được làm lần lượt từ trái sang phải.

### Gợi ý

**Mức 1** — `N03-hint-1`

Biểu thức có dấu ngoặc không, và phép tính nào được ưu tiên cao nhất?

**Mức 2** — `N03-hint-2`

Tính phần trong ngoặc trước, rồi đến nhân và chia, sau cùng mới cộng và trừ.

**Mức 3** — `N03-hint-3`

Với các phép tính cùng cấp, làm lần lượt từ trái sang phải và ghi kết quả của từng bước.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N03-M3-ORIG01-EX-01`

**Đề bài**

Tính 23 + 7 · 9, ghi rõ phép tính được làm trước.

**Lời giải**

Phép nhân được làm trước phép cộng: 7 · 9 = 63. Sau đó cộng: 23 + 63 = 86.

#### Ví dụ 2

Mã: `D-N03-M3-ORIG01-EX-02`

**Đề bài**

Tính 72 : 6 · 2, làm các phép tính cùng cấp theo đúng thứ tự.

**Lời giải**

Chia và nhân cùng cấp nên làm từ trái sang phải: 72 : 6 = 12, rồi 12 · 2 = 24. Nếu nhân trước sẽ ra 72 : 12 = 6, là sai.

#### Ví dụ 3

Mã: `D-N03-M3-ORIG01-EX-03`

**Đề bài**

Tính (20 − 8) · 3 − 45 : (2 + 3), ghi kết quả của từng ngoặc trước.

**Lời giải**

Tính các ngoặc: 20 − 8 = 12 và 2 + 3 = 5. Biểu thức thành 12 · 3 − 45 : 5. Nhân và chia trước: 36 − 9. Kết quả là 27.

## N04 — Phân số tương đương và rút gọn

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `N04-explanation`

Rút gọn phân số bằng cách chia cả tử và mẫu cho cùng một ước chung khác 0. Giá trị phân số không đổi; phân số tối giản khi tử và mẫu nguyên tố cùng nhau.

### Gợi ý

**Mức 1** — `N04-hint-1`

Tử và mẫu có cùng chia hết cho số nào?

**Mức 2** — `N04-hint-2`

Chia cả tử lẫn mẫu cho cùng một ước chung.

**Mức 3** — `N04-hint-3`

Kiểm tra tử và mẫu sau rút gọn còn ước chung lớn hơn 1 không.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N04-M1-ORIG02-EX-01`

**Đề bài**

Rút gọn phân số 32/56 đến tối giản.

**Lời giải**

Ước chung lớn nhất của 32 và 56 là 8. Chia cả hai cho 8 được 4/7.

#### Ví dụ 2

Mã: `D-N04-M1-ORIG02-EX-02`

**Đề bài**

Rút gọn phân số −42/70 đến tối giản.

**Lời giải**

Chia cả tử và mẫu cho 14: −42/70=−3/5. Dấu âm vẫn thuộc giá trị của phân số.

#### Ví dụ 3

Mã: `D-N04-M1-ORIG02-EX-03`

**Đề bài**

Rút gọn phân số 72/120.

**Lời giải**

Ước chung lớn nhất của 72 và 120 là 24. Chia cả tử và mẫu cho 24 được 3/5.

## N05 — Quy đồng và so sánh phân số

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `N05-explanation`

Quy đồng bằng cách nhân cả tử và mẫu của mỗi phân số với cùng một số dương. Khi mẫu đã bằng nhau, dấu so sánh được quyết định bởi hai tử số.

### Gợi ý

**Mức 1** — `N05-hint-1`

Hai mẫu có thể cùng chia hết cho số nào?

**Mức 2** — `N05-hint-2`

Nhân cả tử lẫn mẫu để mỗi phân số có mẫu chung.

**Mức 3** — `N05-hint-3`

Sau khi có hai phân số cùng mẫu dương, hãy đặt dấu theo thứ tự các tử số.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N05-M2-ORIG02-EX-01`

**Đề bài**

Quy đồng rồi thay dấu hỏi trong 4/15 ? 5/18. Ghi cả hai phân số có cùng mẫu.

**Lời giải**

Mẫu chung 90. Nhân cả tử và mẫu của 4/15 với 6, của 5/18 với 5. So sánh 24 và 25 để được 24/90 < 25/90.

#### Ví dụ 2

Mã: `D-N05-M2-ORIG02-EX-02`

**Đề bài**

Quy đồng rồi thay dấu hỏi trong -5/13 ? -7/17. Ghi cả hai phân số có cùng mẫu.

**Lời giải**

Mẫu chung 221. Hai tử mới lần lượt là −85 và −91. Vì −85 gần 0 hơn nên −85/221 > −91/221.

#### Ví dụ 3

Mã: `D-N05-M2-ORIG02-EX-03`

**Đề bài**

Quy đồng rồi thay dấu hỏi trong 16/28 ? 20/35. Ghi cả hai phân số có cùng mẫu.

**Lời giải**

Mẫu chung 140. Nhân phân số thứ nhất với 5/5 và phân số thứ hai với 4/4. Hai phân số đều bằng 80/140.

## N06 — Cộng trừ phân số

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `N06-explanation`

Chỉ cộng hoặc trừ các tử số khi các phân số đã có cùng một mẫu khác 0, thường chọn mẫu dương. Muốn vậy, quy đồng mẫu bằng một mẫu chung, thường là bội chung nhỏ nhất của các mẫu. Cộng hoặc trừ các tử, giữ mẫu chung, rồi rút gọn kết quả.

### Gợi ý

**Mức 1** — `N06-hint-1`

Các mẫu số đã bằng nhau chưa?

**Mức 2** — `N06-hint-2`

Tìm một mẫu chung chia hết cho mọi mẫu, rồi nhân cả tử và mẫu của từng phân số với cùng một số.

**Mức 3** — `N06-hint-3`

Khi đã cùng mẫu, chỉ cộng hoặc trừ các tử, giữ nguyên mẫu, chú ý dấu và rút gọn nếu được.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N06-M3-ORIG01-EX-01`

**Đề bài**

Tính 7/20 + 5/12. Viết kết quả là phân số tối giản.

**Lời giải**

Mẫu chung nhỏ nhất của 20 và 12 là 60. 7/20 = 21/60 và 5/12 = 25/60. Cộng tử: 46/60. Rút gọn cho 2: 23/30.

#### Ví dụ 2

Mã: `D-N06-M3-ORIG01-EX-02`

**Đề bài**

Tính 3/10 − 5/6. Viết kết quả là phân số tối giản, giữ đúng dấu.

**Lời giải**

Mẫu chung nhỏ nhất là 30: 3/10 = 9/30 và 5/6 = 25/30. 9 − 25 = −16 nên kết quả là −16/30. Rút gọn cho 2: −8/15.

#### Ví dụ 3

Mã: `D-N06-M3-ORIG01-EX-03`

**Đề bài**

Tính −5/6 + 3/8 − (−1/4). Viết kết quả là phân số tối giản.

**Lời giải**

Trừ một số âm là cộng số đối: −(−1/4) = +1/4. Mẫu chung là 24: −20/24 + 9/24 + 6/24 = −5/24.

## N07 — Nhân chia phân số

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `N07-explanation`

Khi nhân hai phân số, nhân các tử với nhau và các mẫu với nhau; có thể rút gọn chéo trước. Khi chia cho một phân số khác 0, nhân với phân số nghịch đảo. Giữ đúng quy tắc dấu và viết kết quả tối giản.

### Gợi ý

**Mức 1** — `N07-hint-1`

Phép toán đang là nhân hay chia, và số chia có khác 0 không?

**Mức 2** — `N07-hint-2`

Nếu là phép chia, hãy đổi thành phép nhân với nghịch đảo rồi rút gọn chéo.

**Mức 3** — `N07-hint-3`

Tính tử riêng, mẫu riêng; kiểm tra dấu và ước chung của kết quả cuối.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N07-M1-ORIG02-EX-01`

**Đề bài**

Tính 7/15 × 5/14; ghi phân số tối giản.

**Lời giải**

Rút gọn chéo 7 với 14 và 5 với 15, rồi nhân các tử và các mẫu còn lại để được 1/6.

#### Ví dụ 2

Mã: `D-N07-M1-ORIG02-EX-02`

**Đề bài**

Tính 8/21 : 4/7; ghi phân số tối giản.

**Lời giải**

Đổi phép chia thành 8/21 × 7/4. Rút gọn 8 với 4 và 7 với 21, được 2/3.

#### Ví dụ 3

Mã: `D-N07-M1-ORIG02-EX-03`

**Đề bài**

Tính 4/15 : (−8/25); ghi phân số tối giản.

**Lời giải**

Đổi phép chia thành 4/15 × (−25/8). Rút gọn chéo rồi xét dấu: tích mang dấu âm và bằng −5/6.

## N08 — Chuyển đổi phân số–thập phân–phần trăm

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `N08-explanation`

Mỗi cách viết chỉ thay đổi biểu diễn của cùng một giá trị. Chia tử cho mẫu để có số thập phân hữu hạn, và hiểu phần trăm là số phần trên một trăm.

### Gợi ý

**Mức 1** — `N08-hint-1`

Dạng đích là phân số, thập phân hay phần trăm?

**Mức 2** — `N08-hint-2`

Viết giá trị dưới dạng phân số hoặc số trên một trăm trước.

**Mức 3** — `N08-hint-3`

Sau khi đổi, kiểm tra lại giá trị bằng cách chuyển ngược về dạng ban đầu.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N08-M2-ORIG02-EX-01`

**Đề bài**

Đổi theo yêu cầu 11/20 -> decimal. Viết kết quả bằng dấu chấm thập phân.

**Lời giải**

Nhân cả tử và mẫu với 5 để có 55/100, rồi viết 0,55.

#### Ví dụ 2

Mã: `D-N08-M2-ORIG02-EX-02`

**Đề bài**

Đổi theo yêu cầu 0.315 -> percent. Ghi kèm ký hiệu %.

**Lời giải**

Một phần trăm là một phần của 100. Nhân 0,315 với 100 để được 31,5 rồi gắn ký hiệu %, được 31,5%.

#### Ví dụ 3

Mã: `D-N08-M2-ORIG02-EX-03`

**Đề bài**

Đổi theo yêu cầu 37.5% -> fraction. Ghi phân số tối giản.

**Lời giải**

Viết 37,5% thành 37,5/100. Nhân cả hai với 10 được 375/1000, rồi chia cả hai cho 125 để được 3/8.

## N09 — Lũy thừa với số mũ nguyên

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `N09-explanation`

Với cơ số khác 0, a mũ âm n bằng 1 chia a mũ n. Các quy tắc của số mũ tự nhiên vẫn đúng với số mũ nguyên: nhân hai lũy thừa cùng cơ số thì cộng số mũ, chia thì trừ số mũ, lũy thừa của lũy thừa thì nhân các số mũ.

### Gợi ý

**Mức 1** — `N09-hint-1`

Các lũy thừa có cùng cơ số không, và đây là phép nhân, phép chia hay lũy thừa của lũy thừa?

**Mức 2** — `N09-hint-2`

Giữ nguyên cơ số, rồi cộng, trừ hoặc nhân các số mũ theo đúng phép tính, chú ý dấu của số mũ âm.

**Mức 3** — `N09-hint-3`

Nếu số mũ cuối cùng âm, đổi sang một chia cho lũy thừa có số mũ dương để tính giá trị.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N09-M3-ORIG01-EX-01`

**Đề bài**

Viết 7⁻³ · 7² dưới dạng một lũy thừa rồi tính chính xác. Nộp dạng cơ số^số mũ = giá trị.

**Lời giải**

Cùng cơ số 7 nên cộng số mũ: −3 + 2 = −1. Vậy tích bằng 7⁻¹ = 1/7.

#### Ví dụ 2

Mã: `D-N09-M3-ORIG01-EX-02`

**Đề bài**

Viết 3⁻¹ : 3² dưới dạng một lũy thừa rồi tính chính xác. Nộp dạng cơ số^số mũ = giá trị.

**Lời giải**

Cùng cơ số 3 nên trừ số mũ: −1 − 2 = −3. Vậy thương bằng 3⁻³ = 1/27.

#### Ví dụ 3

Mã: `D-N09-M3-ORIG01-EX-03`

**Đề bài**

Viết ((3/4)⁻¹)² dưới dạng một lũy thừa rồi tính chính xác. Nộp dạng (cơ số)^số mũ = giá trị, cơ số phân số đặt trong ngoặc.

**Lời giải**

Lũy thừa của lũy thừa nên nhân số mũ: (−1) · 2 = −2. (3/4)⁻² là nghịch đảo của (3/4)² = 9/16, nên bằng 16/9.

## N10 — Căn bậc hai số học

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `N10-explanation`

Căn bậc hai số học √a là số không âm có bình phương bằng a. Căn có giá trị thực khi a ≥ 0; vì vậy √a không đồng nghĩa với hai nghiệm của phương trình u²=a.

### Gợi ý

**Mức 1** — `N10-hint-1`

Số dưới dấu căn có thỏa điều kiện để căn bậc hai số học tồn tại trong tập số thực không?

**Mức 2** — `N10-hint-2`

Tìm số không âm mà bình phương bằng số dưới dấu căn; nếu không là số chính phương thì giữ căn chính xác.

**Mức 3** — `N10-hint-3`

Thử bình phương giá trị không âm em nêu và đối chiếu với số dưới dấu căn.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-N10-M1-ORIG02-EX-01`

**Đề bài**

Tính √676.

**Lời giải**

Vì 26 là số không âm và 26² = 676 nên √676 = 26.

#### Ví dụ 2

Mã: `D-N10-M1-ORIG02-EX-02`

**Đề bài**

Tính √(169/225).

**Lời giải**

√(169/225)=√169/√225=13/15 vì cả tử và mẫu đều lấy căn không âm.

#### Ví dụ 3

Mã: `D-N10-M1-ORIG02-EX-03`

**Đề bài**

Tính √(9×49).

**Lời giải**

Tính dưới dấu căn: 9×49=441. Vì 21 không âm và 21²=441 nên √(9×49)=21.

## A01 — Thay giá trị vào biểu thức

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `A01-explanation`

Đặt giá trị được cho vào từng vị trí của biến. Dùng ngoặc khi thế số âm hoặc phân số, rồi thực hiện phép tính theo thứ tự.

### Gợi ý

**Mức 1** — `A01-hint-1`

Biểu thức có mấy vị trí cần thay x?

**Mức 2** — `A01-hint-2`

Khi thế số âm, đặt số đó vào ngoặc ở cả vị trí có bình phương.

**Mức 3** — `A01-hint-3`

Tính từng tích và lũy thừa trước khi cộng các hạng tử.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A01-M2-ORIG02-EX-01`

**Đề bài**

Tính giá trị -8*x-17 tại x = -5.

**Lời giải**

Thế −5 vào mọi vị trí của x. Tích (−8)(−5) bằng 40, sau đó 40 − 17 bằng 23.

#### Ví dụ 2

Mã: `D-A01-M2-ORIG02-EX-02`

**Đề bài**

Tính giá trị 4*x*x+9*x-11 tại x = -3.

**Lời giải**

Với x = −3, bình phương của x là 9. Tính 4 × 9 + 9 × (−3) − 11 = 36 − 27 − 11 = −2.

#### Ví dụ 3

Mã: `D-A01-M2-ORIG02-EX-03`

**Đề bài**

Tính giá trị 6*x*x+5*x-1 tại x = 1/3. Ghi kết quả chính xác.

**Lời giải**

Thế x = 1/3, nên x² = 1/9. Khi đó 6/9 + 5/3 − 1 = 2/3 + 5/3 − 3/3 = 4/3.

## A02 — Tính phân phối

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `A02-explanation`

Muốn nhân một số với một tổng hoặc hiệu, nhân số đó với từng hạng tử trong ngoặc và giữ đúng dấu của từng tích. Dấu trừ trước ngoặc làm đổi dấu mọi hạng tử trong ngoặc. Khai triển xong thì thu gọn các hạng tử đồng dạng.

### Gợi ý

**Mức 1** — `A02-hint-1`

Trong ngoặc có mấy hạng tử, và số đứng trước ngoặc mang dấu gì?

**Mức 2** — `A02-hint-2`

Viết riêng một tích cho mỗi hạng tử trong ngoặc trước khi bỏ ngoặc.

**Mức 3** — `A02-hint-3`

Xét dấu của từng tích, rồi gom các hạng tử chứa x với nhau và các số với nhau.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A02-M3-ORIG01-EX-01`

**Đề bài**

Khai triển 8(3x − 5).

**Lời giải**

Nhân 8 với từng hạng tử: 8 · 3x = 24x và 8 · (−5) = −40. Vậy 8(3x − 5) = 24x − 40.

#### Ví dụ 2

Mã: `D-A02-M3-ORIG01-EX-02`

**Đề bài**

Bỏ ngoặc và khai triển −(6x + 5).

**Lời giải**

Dấu trừ trước ngoặc đổi dấu mọi hạng tử: 6x thành −6x và +5 thành −5. Vậy −(6x + 5) = −6x − 5.

#### Ví dụ 3

Mã: `D-A02-M3-ORIG01-EX-03`

**Đề bài**

Khai triển rồi thu gọn 4(3x − 1) − 3(2x + 5).

**Lời giải**

Khai triển: 4(3x − 1) = 12x − 4 và −3(2x + 5) = −6x − 15. Gom lại: 12x − 6x = 6x và −4 − 15 = −19. Kết quả là 6x − 19.

## A03 — Thu gọn hạng tử đồng dạng

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `A03-explanation`

Hạng tử đồng dạng có cùng phần biến với cùng số mũ. Cộng hoặc trừ hệ số của chúng, giữ nguyên phần biến; hằng số chỉ gộp với hằng số.

### Gợi ý

**Mức 1** — `A03-hint-1`

Các hạng tử có cùng phần biến và cùng số mũ không?

**Mức 2** — `A03-hint-2`

Nhóm riêng từng loại phần biến rồi tính hệ số.

**Mức 3** — `A03-hint-3`

Viết lại mỗi nhóm bằng một hệ số mới nhân với phần biến không đổi.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A03-M1-ORIG02-EX-01`

**Đề bài**

Thu gọn biểu thức 11x−4x.

**Lời giải**

Hai hạng tử cùng chứa x bậc nhất. Cộng hệ số 11−4=7 và giữ nguyên x.

#### Ví dụ 2

Mã: `D-A03-M1-ORIG02-EX-02`

**Đề bài**

Thu gọn biểu thức 6x−7+2x+3.

**Lời giải**

Gom hạng tử chứa x: 6x+2x=8x. Gom hằng số: −7+3=−4. Kết quả là 8x−4.

#### Ví dụ 3

Mã: `D-A03-M1-ORIG02-EX-03`

**Đề bài**

Thu gọn biểu thức 7x²−3x+2x²+6x.

**Lời giải**

Gom riêng x²: 7x²+2x²=9x²; gom riêng x: −3x+6x=3x. Không gộp hai loại phần biến với nhau.

## A04 — Nhân đơn thức và đa thức

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `A04-explanation`

Nhân từng hạng tử của một thừa số với từng hạng tử của thừa số còn lại. Cuối cùng cộng các hệ số của những hạng tử có cùng phần biến.

### Gợi ý

**Mức 1** — `A04-hint-1`

Mỗi hạng tử bên trái phải đi với mấy hạng tử bên phải?

**Mức 2** — `A04-hint-2`

Viết riêng các tích trước khi thu gọn.

**Mức 3** — `A04-hint-3`

Nhóm các tích có cùng bậc, đặc biệt kiểm tra dấu của nhóm bậc nhất.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A04-M2-ORIG02-EX-01`

**Đề bài**

Khai triển rồi thu gọn 7*x*(2*x-9).

**Lời giải**

Nhân 7x với 2x được 14x². Nhân 7x với −9 được −63x. Hai hạng tử khác bậc nên giữ 14x² − 63x.

#### Ví dụ 2

Mã: `D-A04-M2-ORIG02-EX-02`

**Đề bài**

Khai triển rồi thu gọn -4*(3*x*x+7*x-13).

**Lời giải**

Nhân −4 lần lượt với 3x², 7x và −13. Ba tích là −12x², −28x và 52, nên đa thức là −12x² − 28x + 52.

#### Ví dụ 3

Mã: `D-A04-M2-ORIG02-EX-03`

**Đề bài**

Khai triển rồi thu gọn (2*x+7)*(3*x-5).

**Lời giải**

Bốn tích là 6x², −10x, 21x và −35. Gộp hai hạng tử bậc nhất thành 11x, được 6x² + 11x − 35.

## A05 — Bình phương một tổng/hiệu

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `A05-explanation`

Bình phương một tổng: (a + b)² = a² + 2ab + b². Bình phương một hiệu: (a − b)² = a² − 2ab + b². Hạng tử giữa là hai lần tích của hai số hạng, và bình phương của một số luôn không âm.

### Gợi ý

**Mức 1** — `A05-hint-1`

Biểu thức là bình phương của một tổng hay của một hiệu, và hai số hạng a, b là gì?

**Mức 2** — `A05-hint-2`

Tính lần lượt a², hai lần tích 2ab và b², chú ý dấu của hạng tử giữa.

**Mức 3** — `A05-hint-3`

Kiểm tra lại bằng cách nhân hai thừa số giống nhau và đếm đủ bốn tích.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A05-M3-ORIG01-EX-01`

**Đề bài**

Dùng hằng đẳng thức để khai triển (x + 7)². Viết kết quả đã thu gọn.

**Lời giải**

Với a = x và b = 7: a² = x², 2ab = 2 · x · 7 = 14x, b² = 49. Vậy (x + 7)² = x² + 14x + 49.

#### Ví dụ 2

Mã: `D-A05-M3-ORIG01-EX-02`

**Đề bài**

Dùng hằng đẳng thức để khai triển (x − 5)². Viết kết quả đã thu gọn.

**Lời giải**

Với a = x và b = 5: a² = x², 2ab = 10x mang dấu trừ, b² = 25. Vậy (x − 5)² = x² − 10x + 25.

#### Ví dụ 3

Mã: `D-A05-M3-ORIG01-EX-03`

**Đề bài**

Dùng hằng đẳng thức để khai triển (6 − x)². Viết kết quả đã thu gọn.

**Lời giải**

Với a = 6 và b = x: a² = 36, 2ab = 12x mang dấu trừ, b² = x². Vậy (6 − x)² = x² − 12x + 36.

## A06 — Hiệu hai bình phương

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `A06-explanation`

Hiệu hai bình phương có dạng A²−B²=(A−B)(A+B). Ngược lại, tích hai biểu thức liên hợp (A+B)(A−B) bằng A²−B²; không được nhầm với bình phương của một tổng hoặc hiệu.

### Gợi ý

**Mức 1** — `A06-hint-1`

Hai phần có phải là hai bình phương đang được trừ cho nhau, hay là hai biểu thức liên hợp đang nhân?

**Mức 2** — `A06-hint-2`

Xác định A và B rồi áp dụng A²−B²=(A−B)(A+B), giữ dấu trừ giữa hai bình phương.

**Mức 3** — `A06-hint-3`

Khai triển lại tích hoặc bình phương từng thành phần để kiểm tra cả dấu lẫn hệ số.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A06-M1-ORIG02-EX-01`

**Đề bài**

Khai triển (2x+7)(2x−7) bằng hằng đẳng thức hiệu hai bình phương.

**Lời giải**

Đặt A=2x, B=7. Tích hai liên hợp bằng A²−B²=(2x)²−7²=4x²−49.

#### Ví dụ 2

Mã: `D-A06-M1-ORIG02-EX-02`

**Đề bài**

Phân tích 4x²−121 thành nhân tử.

**Lời giải**

Nhận ra 4x²−121=(2x)²−11². Áp dụng hiệu hai bình phương để được (2x+11)(2x−11).

#### Ví dụ 3

Mã: `D-A06-M1-ORIG02-EX-03`

**Đề bài**

Phân tích (3x+1)²−4 thành nhân tử.

**Lời giải**

Đặt A=3x+1. Khi đó A²−4=A²−2²=(A−2)(A+2)=(3x−1)(3x+3).

## A07 — Phân tích nhân tử bằng đặt nhân tử chung

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `A07-explanation`

Tìm ước chung lớn nhất của các hệ số và bậc nhỏ nhất của biến xuất hiện ở mọi hạng tử. Đưa nhân tử chung dương ra ngoài ngoặc, rồi nhân ngược để kiểm tra.

### Gợi ý

**Mức 1** — `A07-hint-1`

Hạng tử nào có ít thừa số x nhất?

**Mức 2** — `A07-hint-2`

Tìm ước dương chung lớn nhất của các hệ số trước.

**Mức 3** — `A07-hint-3`

Chia từng hạng tử cho nhân tử chung rồi viết kết quả dưới dạng một tích.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A07-M2-ORIG02-EX-01`

**Đề bài**

Đặt nhân tử chung lớn nhất của 35*x+49, chọn hệ số của nhân tử chung dương. Nộp kết quả ở dạng tích.

**Lời giải**

Ước chung lớn nhất của 35 và 49 là 7. Hạng tử 49 không chứa x nên nhân tử chung là 7. Chia mỗi hạng tử cho 7 được 7(5x + 7).

#### Ví dụ 2

Mã: `D-A07-M2-ORIG02-EX-02`

**Đề bài**

Đặt nhân tử chung lớn nhất của 17*x*x+6*x, chọn hệ số của nhân tử chung dương. Nộp kết quả ở dạng tích.

**Lời giải**

Hệ số 17 và 6 nguyên tố cùng nhau. Bậc nhỏ nhất của x là 1, nên đặt x ra ngoài để được x(17x + 6).

#### Ví dụ 3

Mã: `D-A07-M2-ORIG02-EX-03`

**Đề bài**

Đặt nhân tử chung lớn nhất của 32*x*x+56*x, chọn hệ số của nhân tử chung dương. Nộp kết quả ở dạng tích.

**Lời giải**

Ước chung lớn nhất của 32 và 56 là 8. Cả hai hạng tử có x và bậc nhỏ nhất là 1. Chia cho 8x để được 8x(4x + 7).

## A08 — Phân tích nhân tử bằng hằng đẳng thức/nhóm

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `A08-explanation`

Hiệu hai bình phương: a² − b² = (a − b)(a + b). Bình phương một tổng hoặc hiệu: a² ± 2ab + b² = (a ± b)². Với bốn hạng tử, nhóm hai cặp sao cho mỗi cặp có nhân tử chung và phần còn lại trong ngoặc giống nhau, rồi đặt ngoặc đó ra ngoài.

### Gợi ý

**Mức 1** — `A08-hint-1`

Biểu thức có dạng hiệu hai bình phương, bình phương một tổng hoặc hiệu, hay có bốn hạng tử để nhóm?

**Mức 2** — `A08-hint-2`

Xác định a và b, rồi kiểm tra hạng tử giữa có bằng hai lần tích của a và b không; với bốn hạng tử, đặt nhân tử chung trong từng cặp.

**Mức 3** — `A08-hint-3`

Nhân ngược các nhân tử vừa tìm để kiểm tra có ra đúng biểu thức ban đầu không, chú ý dấu.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A08-M3-ORIG01-EX-01`

**Đề bài**

Phân tích x² − 64 thành nhân tử. Nộp dạng tích của các nhân tử bậc nhất.

**Lời giải**

x² − 64 = x² − 8² nên áp dụng a² − b² = (a − b)(a + b) với a = x, b = 8: kết quả (x − 8)(x + 8).

#### Ví dụ 2

Mã: `D-A08-M3-ORIG01-EX-02`

**Đề bài**

Phân tích x² − 14x + 49 thành nhân tử. Nộp dạng tích của các nhân tử bậc nhất.

**Lời giải**

x² = x · x, 49 = 7 · 7 và 14x = 2 · x · 7 mang dấu trừ. Vậy x² − 14x + 49 = (x − 7)², tức (x − 7)(x − 7).

#### Ví dụ 3

Mã: `D-A08-M3-ORIG01-EX-03`

**Đề bài**

Nhóm các hạng tử để phân tích x² + 4x − 2x − 8 thành nhân tử. Nộp dạng tích của các nhân tử bậc nhất.

**Lời giải**

Nhóm (x² + 4x) − (2x + 8) = x(x + 4) − 2(x + 4). Hai nhóm có chung (x + 4) nên kết quả là (x + 4)(x − 2).

## A09 — Rút gọn phân thức và điều kiện xác định

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `A09-explanation`

Điều kiện xác định của phân thức được lấy từ mẫu ban đầu và yêu cầu mẫu khác 0. Khi rút gọn, chỉ triệt tiêu nhân tử chung; mọi giá trị bị loại từ mẫu ban đầu vẫn phải được giữ trong kết luận.

### Gợi ý

**Mức 1** — `A09-hint-1`

Mẫu ban đầu bằng 0 tại những giá trị nào?

**Mức 2** — `A09-hint-2`

Phân tích tử và mẫu thành nhân tử, rồi chỉ triệt tiêu nhân tử chung.

**Mức 3** — `A09-hint-3`

Ghi tập giá trị bị loại từ mẫu gốc bên cạnh phân thức đã rút gọn.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A09-M1-ORIG02-EX-01`

**Đề bài**

Rút gọn (4x+28)/(x+7) và ghi điều kiện xác định.

**Lời giải**

Tử số là 4(x+7). Triệt tiêu nhân tử chung x+7 sau khi nêu điều kiện x≠−7; kết quả là 4.

#### Ví dụ 2

Mã: `D-A09-M1-ORIG02-EX-02`

**Đề bài**

Rút gọn (x²−81)/(x+9) và ghi điều kiện xác định.

**Lời giải**

Phân tích x²−81=(x−9)(x+9). Mẫu gốc yêu cầu x≠−9; sau khi rút gọn còn x−9.

#### Ví dụ 3

Mã: `D-A09-M1-ORIG02-EX-03`

**Trạng thái: lời giải bổ sung đã kiểm tra đáp án bằng máy, chờ người duyệt.**

**Đề bài**

Rút gọn (x²−5x+6)/(x²−4) và ghi đầy đủ điều kiện xác định.

**Lời giải**

Điều kiện xác định lấy từ mẫu ban đầu: x² − 4 ≠ 0, tức x ≠ −2 và x ≠ 2. Phân tích tử x² − 5x + 6 = (x − 2)(x − 3) và mẫu x² − 4 = (x − 2)(x + 2). Trên miền xác định, rút gọn nhân tử x − 2 để được (x − 3)/(x + 2). Kết luận: phân thức rút gọn là (x − 3)/(x + 2), với x ≠ −2 và x ≠ 2; vẫn giữ cả hai giá trị loại từ mẫu gốc.

## A10 — Cộng trừ nhân chia phân thức

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `A10-explanation`

Ghi điều kiện xác định của từng phân thức từ đầu. Khi chia, loại thêm các giá trị làm phân thức chia bằng 0. Điều kiện đã ghi vẫn giữ sau khi rút gọn.

### Gợi ý

**Mức 1** — `A10-hint-1`

Mẫu gốc nào có thể bằng 0?

**Mức 2** — `A10-hint-2`

Chọn quy tắc quy đồng, nhân trực tiếp hoặc nhân nghịch đảo theo phép toán.

**Mức 3** — `A10-hint-3`

Sau khi khử nhân tử, hãy kiểm tra lại tập giá trị bị loại lúc đầu.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-A10-M2-ORIG02-EX-01`

**Trạng thái: lời giải bổ sung đã kiểm tra đáp án bằng máy, chờ người duyệt.**

**Đề bài**

Thực hiện phép cộng hoặc trừ đã cho trong -; 4*x+1|x-4; x+2|x+3. Dấu | ngăn tử và mẫu. Nộp phân thức rút gọn và tập giá trị loại, ngăn bằng dấu chấm phẩy.

**Lời giải**

Điều kiện: x ≠ 4 và x ≠ −3. Quy đồng hai phân thức theo mẫu chung (x − 4)(x + 3). Tử mới là (4x + 1)(x + 3) − (x + 2)(x − 4). Khai triển từng tích: (4x + 1)(x + 3) = 4x² + 13x + 3 và (x + 2)(x − 4) = x² − 2x − 8. Trừ cả đa thức thứ hai được 3x² + 15x + 11. Tử có giá trị 119 tại x = 4 và −7 tại x = −3, nên không chứa nhân tử x − 4 hoặc x + 3 để rút gọn tiếp. Kết quả là (3x² + 15x + 11)/((x − 4)(x + 3)), với x ≠ 4 và x ≠ −3.

#### Ví dụ 2

Mã: `D-A10-M2-ORIG02-EX-02`

**Đề bài**

Thực hiện phép nhân hai phân thức *; x-8|x+9; x+9|x-2. Dấu | ngăn tử và mẫu. Nộp phân thức rút gọn và tập giá trị loại, ngăn bằng dấu chấm phẩy.

**Lời giải**

Mẫu ban đầu loại x = −9 và x = 2. Nhân tử với tử, mẫu với mẫu rồi khử x + 9, được (x − 8)/(x − 2) với cả hai điều kiện ban đầu.

#### Ví dụ 3

Mã: `D-A10-M2-ORIG02-EX-03`

**Đề bài**

Chia phân thức thứ nhất cho phân thức thứ hai trong /; x+4|x-8; x+4|x-11. Dấu | ngăn tử và mẫu. Nộp phân thức rút gọn và tập giá trị loại.

**Lời giải**

Hai mẫu ban đầu loại x = 8 và x = 11. Số chia cũng phải khác 0, nên loại x = −4. Nhân nghịch đảo rồi khử x + 4 được (x − 11)/(x − 8).

## E01 — Phép biến đổi tương đương và điều kiện

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `E01-explanation`

Hai phương trình tương đương khi có cùng tập nghiệm. Cộng hoặc trừ cùng một biểu thức ở hai vế, hoặc nhân, chia hai vế cho cùng một số khác 0, cho phương trình tương đương. Khi hai vế có ngoặc, khai triển và thu gọn từng vế trước khi chuyển vế.

### Gợi ý

**Mức 1** — `E01-hint-1`

Em định làm phép biến đổi nào, và có làm giống nhau ở cả hai vế không?

**Mức 2** — `E01-hint-2`

Khi chuyển một hạng tử sang vế kia thì đổi dấu nó; khi nhân hoặc chia hai vế thì dùng số khác 0.

**Mức 3** — `E01-hint-3`

Nếu có ngoặc, nhân số ngoài ngoặc với mọi hạng tử bên trong, thu gọn từng vế rồi mới chuyển vế.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E01-M3-ORIG01-EX-01`

**Đề bài**

Giải phương trình x/4 − 2 = 3 trên số thực, ghi phép biến đổi tương đương ở từng bước.

**Lời giải**

Cộng 2 vào hai vế: x/4 = 5. Nhân hai vế với 4, là số khác 0: x = 20. Thử lại: 20/4 − 2 = 3.

#### Ví dụ 2

Mã: `D-E01-M3-ORIG01-EX-02`

**Đề bài**

Giải phương trình 9x − 5 = 4x + 20 trên số thực, ghi phép biến đổi tương đương ở từng bước.

**Lời giải**

Trừ 4x ở hai vế: 5x − 5 = 20. Cộng 5 vào hai vế: 5x = 25. Chia hai vế cho 5: x = 5.

#### Ví dụ 3

Mã: `D-E01-M3-ORIG01-EX-03`

**Đề bài**

Giải phương trình 2(3x − 4) = 3(x + 2) + 4 trên số thực, ghi phép biến đổi tương đương ở từng bước.

**Lời giải**

Khai triển hai vế: 6x − 8 = 3x + 6 + 4, tức 6x − 8 = 3x + 10. Trừ 3x ở hai vế: 3x − 8 = 10. Cộng 8 vào hai vế: 3x = 18. Chia hai vế cho 3: x = 6. Thử lại: 2(18 − 4) = 28 và 3(6 + 2) + 4 = 28.

## E02 — Phương trình bậc nhất một ẩn

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `E02-explanation`

Giải phương trình bậc nhất bằng cách thực hiện cùng một phép biến đổi tương đương ở hai vế. Thu gọn, chuyển hằng số và chia cho hệ số khác 0; với hệ số âm, giữ đúng dấu khi chia.

### Gợi ý

**Mức 1** — `E02-hint-1`

Mục tiêu là đưa phương trình về dạng hệ số nhân với ẩn bằng một hằng số.

**Mức 2** — `E02-hint-2`

Thực hiện cùng phép cộng/trừ ở hai vế; khi có ngoặc, phân phối đủ mọi hạng tử.

**Mức 3** — `E02-hint-3`

Sau khi thu gọn hai vế, chia cả hai vế cho hệ số của ẩn và thử lại nghiệm.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E02-M1-ORIG02-EX-01`

**Trạng thái: lời giải bổ sung đã kiểm tra đáp án bằng máy, chờ người duyệt.**

**Đề bài**

Giải phương trình 9x+4=58.

**Lời giải**

Trừ 4 ở cả hai vế: 9x + 4 = 58 tương đương 9x = 54. Chia cả hai vế cho 9, được x = 6. Thử lại: 9 · 6 + 4 = 54 + 4 = 58, đúng bằng vế phải. Vậy phương trình có nghiệm duy nhất x = 6.

#### Ví dụ 2

Mã: `D-E02-M1-ORIG02-EX-02`

**Trạng thái: lời giải bổ sung đã kiểm tra đáp án bằng máy, chờ người duyệt.**

**Đề bài**

Giải phương trình 3(x+4)=42.

**Lời giải**

Phân phối 3 vào cả hai hạng tử trong ngoặc: 3(x + 4) = 42 tương đương 3x + 12 = 42. Trừ 12 ở cả hai vế, được 3x = 30. Chia cả hai vế cho 3, được x = 10. Thử lại: 3(10 + 4) = 3 · 14 = 42. Vậy nghiệm duy nhất là x = 10.

#### Ví dụ 3

Mã: `D-E02-M1-ORIG02-EX-03`

**Trạng thái: lời giải bổ sung đã kiểm tra đáp án bằng máy, chờ người duyệt.**

**Đề bài**

Giải phương trình 7x−8=3x+24.

**Lời giải**

Từ 7x − 8 = 3x + 24, trừ 3x ở cả hai vế để được 4x − 8 = 24. Cộng 8 vào cả hai vế: 4x = 32. Chia cả hai vế cho 4: x = 8. Thử lại: vế trái là 7 · 8 − 8 = 48 và vế phải là 3 · 8 + 24 = 48. Vậy nghiệm duy nhất là x = 8.

## E03 — Lập phương trình từ bài toán bằng lời

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `E03-explanation`

Đặt x cho đúng đại lượng chưa biết, ghi đơn vị và điều kiện, rồi dịch từng quan hệ trong đề thành biểu thức. Hai vế của phương trình phải biểu diễn cùng một đại lượng.

### Gợi ý

**Mức 1** — `E03-hint-1`

Đại lượng nào chưa biết và có đơn vị gì?

**Mức 2** — `E03-hint-2`

Viết biểu thức cho từng nhóm cùng đơn vị.

**Mức 3** — `E03-hint-3`

Đặt tổng các phần bằng tổng đã cho rồi kiểm tra điều kiện của x.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E03-M2-ORIG02-EX-01`

**Đề bài**

Ba khay có cùng số gói và 8 gói để ngoài, tổng 29 gói. Đặt x là số món trong mỗi nhóm rồi lập phương trình theo dữ kiện. Nộp theo mẫu x; đơn vị; nguyên dương; phương trình.

**Lời giải**

Gọi x là số gói trong mỗi khay, đơn vị gói, x nguyên dương. Ba khay có 3x gói. Cộng 8 gói ngoài và đối chiếu tổng 29, được 3x + 8 = 29.

#### Ví dụ 2

Mã: `D-E03-M2-ORIG02-EX-02`

**Đề bài**

Hai quầy có tổng 55 vé, quầy sau có nhiều hơn quầy trước 11 vé. Đặt x là số lượng ít hơn rồi lập phương trình theo dữ kiện. Nộp theo mẫu x; đơn vị; nguyên dương; phương trình.

**Lời giải**

Gọi x là số vé ở quầy trước, đơn vị vé, x nguyên dương. Quầy sau có x + 11 vé. Tổng 55 cho phương trình x + (x + 11) = 55.

#### Ví dụ 3

Mã: `D-E03-M2-ORIG02-EX-03`

**Đề bài**

Có 67 túi, chuyển cùng số túi trong 3 chuyến thì còn 40 túi. Đặt x là số món lấy mỗi lượt rồi lập phương trình theo dữ kiện. Nộp theo mẫu x; đơn vị; nguyên dương; phương trình.

**Lời giải**

Gọi x là số túi chuyển mỗi chuyến, đơn vị túi, x nguyên dương. Ba chuyến chuyển 3x túi. Lấy 67 trừ 3x và đặt bằng 40, được 67 − 3x = 40.

## E04 — Phương trình tích

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `E04-explanation`

Một tích bằng 0 khi và chỉ khi ít nhất một thừa số bằng 0. Vì vậy phương trình A · B = 0 tương đương với A = 0 hoặc B = 0. Nếu hai vế còn chung một nhân tử, chuyển hết về một vế rồi đặt nhân tử chung, không chia hai vế cho biểu thức chứa ẩn vì có thể mất nghiệm.

### Gợi ý

**Mức 1** — `E04-hint-1`

Phương trình đã có dạng một tích bằng 0 chưa?

**Mức 2** — `E04-hint-2`

Nếu chưa, chuyển mọi hạng tử về một vế và đặt nhân tử chung; không chia hai vế cho biểu thức chứa x.

**Mức 3** — `E04-hint-3`

Cho từng nhân tử bằng 0, giải từng phương trình bậc nhất rồi gộp các nghiệm vào một tập.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E04-M3-ORIG01-EX-01`

**Đề bài**

Giải phương trình (x − 3)(x + 8) = 0. Nộp tập nghiệm dạng {nghiệm 1; nghiệm 2}.

**Lời giải**

Tích bằng 0 nên x − 3 = 0 hoặc x + 8 = 0. Từ đó x = 3 hoặc x = −8. Tập nghiệm {3; −8}.

#### Ví dụ 2

Mã: `D-E04-M3-ORIG01-EX-02`

**Đề bài**

Giải phương trình (4x − 1)(2x + 5) = 0. Nộp tập nghiệm dạng {nghiệm 1; nghiệm 2}.

**Lời giải**

4x − 1 = 0 cho 4x = 1, x = 1/4. 2x + 5 = 0 cho 2x = −5, x = −5/2. Tập nghiệm {1/4; −5/2}.

#### Ví dụ 3

Mã: `D-E04-M3-ORIG01-EX-03`

**Đề bài**

Giải phương trình x(x + 5) = 2(x + 5). Nộp tập nghiệm dạng {nghiệm 1; nghiệm 2}.

**Lời giải**

Chuyển vế: x(x + 5) − 2(x + 5) = 0, đặt nhân tử chung: (x + 5)(x − 2) = 0. Vậy x = −5 hoặc x = 2.

## E05 — Phương trình chứa ẩn ở mẫu

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `E05-explanation`

Với phương trình chứa ẩn ở mẫu, lập điều kiện xác định từ từng mẫu trước khi khử mẫu. Sau khi giải phương trình tương đương trên miền xác định, loại mọi nghiệm làm mẫu ban đầu bằng 0.

### Gợi ý

**Mức 1** — `E05-hint-1`

Có những mẫu chứa ẩn nào, và giá trị nào làm từng mẫu bằng 0?

**Mức 2** — `E05-hint-2`

Khử mẫu sau khi đã ghi điều kiện, giải phương trình thu được rồi kiểm tra từng nghiệm.

**Mức 3** — `E05-hint-3`

Giữ nguyên toàn bộ giá trị bị loại; nghiệm trùng với một giá trị đó phải bị loại khỏi tập nghiệm.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E05-M1-ORIG02-EX-01`

**Đề bài**

Giải phương trình (x+7)/(x−3)=2; ghi điều kiện và tập nghiệm.

**Lời giải**

Điều kiện là x≠3. Khử mẫu được x+7=2(x−3), suy ra nghiệm x=13; nghiệm này thỏa điều kiện.

#### Ví dụ 2

Mã: `D-E05-M1-ORIG02-EX-02`

**Đề bài**

Giải phương trình (x²−16)/(x−4)=1; giữ điều kiện từ mẫu ban đầu.

**Lời giải**

Mẫu gốc cho x≠4. Phân tích tử và rút gọn trên miền đó thành x+4=1, nên x=−3; nghiệm không bị loại.

#### Ví dụ 3

Mã: `D-E05-M1-ORIG02-EX-03`

**Đề bài**

Giải phương trình (x²−25)/(x−5)=10; đối chiếu nghiệm với điều kiện.

**Lời giải**

Điều kiện x≠5. Rút gọn trên miền xác định được x+5=10 nên giá trị ứng viên là 5; giá trị này bị loại, vậy phương trình vô nghiệm.

## E06 — Phương trình bậc hai và biệt thức

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `E06-explanation`

Với ax²+bx+c=0 và a khác 0, biệt thức b²−4ac quyết định số nghiệm thực. Khi có nghiệm, thay các hệ số đúng dấu vào công thức nghiệm.

### Gợi ý

**Mức 1** — `E06-hint-1`

Xác định a, b, c và giữ dấu của từng hệ số.

**Mức 2** — `E06-hint-2`

Tính biệt thức trước rồi xác định có bao nhiêu nghiệm thực.

**Mức 3** — `E06-hint-3`

Nếu có nghiệm, kiểm tra mẫu 2a và thử thay lại phương trình.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E06-M2-ORIG02-EX-01`

**Đề bài**

Tính biệt thức rồi giải x*x-8 = 0. Nộp biệt thức và tập nghiệm, ngăn bằng dấu chấm phẩy. Dùng sqrt(n) cho căn chính xác nếu cần.

**Lời giải**

Với x² − 8 = 0, a = 1, b = 0, c = −8 nên biệt thức là 32. Hai nghiệm là ±√32/2, rút gọn thành ±2√2.

#### Ví dụ 2

Mã: `D-E06-M2-ORIG02-EX-02`

**Đề bài**

Tính biệt thức rồi giải 25*x*x+20*x+4 = 0. Nộp biệt thức và tập nghiệm, ngăn bằng dấu chấm phẩy.

**Lời giải**

Biệt thức 20² − 4 × 25 × 4 bằng 0. Phương trình có nghiệm kép −20/(2 × 25) = −2/5.

#### Ví dụ 3

Mã: `D-E06-M2-ORIG02-EX-03`

**Đề bài**

Tính biệt thức rồi giải 5*x*x+4*x+3 = 0 trên số thực. Nộp biệt thức và tập nghiệm, ngăn bằng dấu chấm phẩy.

**Lời giải**

Biệt thức 4² − 4 × 5 × 3 bằng −44. Biệt thức âm nên tập nghiệm thực rỗng.

## E07 — Hệ thức Viète cơ bản

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `E07-explanation`

Nếu phương trình ax² + bx + c = 0 (a ≠ 0) có hai nghiệm, tức biệt thức không âm, thì tổng hai nghiệm S = −b/a và tích P = c/a. Ngược lại, hai số có tổng S và tích P là nghiệm của x² − Sx + P = 0, khi S² − 4P không âm.

### Gợi ý

**Mức 1** — `E07-hint-1`

Phương trình có nghiệm không? Hãy kiểm tra biệt thức trước khi dùng hệ thức Viète.

**Mức 2** — `E07-hint-2`

Xác định đúng a, b, c kèm dấu, rồi dùng tổng bằng −b/a và tích bằng c/a.

**Mức 3** — `E07-hint-3`

Khi đã biết một nghiệm, lấy tổng trừ nghiệm đó để tìm nghiệm còn lại; nếu nghiệm đã biết khác 0 thì cũng có thể lấy tích chia cho nghiệm đó.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E07-M3-ORIG01-EX-01`

**Đề bài**

Không giải phương trình 3x² − 8x + 2 = 0. Kiểm tra phương trình có nghiệm, rồi dùng hệ thức Viète tính tổng S và tích P của hai nghiệm. Nộp dạng S=...; P=....

**Lời giải**

a = 3, b = −8, c = 2. Biệt thức 64 − 24 = 40 > 0 nên có hai nghiệm. S = −b/a = 8/3 và P = c/a = 2/3.

#### Ví dụ 2

Mã: `D-E07-M3-ORIG01-EX-02`

**Đề bài**

Phương trình 2x² − 7x + 3 = 0 có một nghiệm x = 3. Dùng hệ thức Viète tìm nghiệm còn lại. Nộp dạng x=....

**Lời giải**

Tổng hai nghiệm là −b/a = 7/2. Một nghiệm là 3 nên nghiệm còn lại là 7/2 − 3 = 1/2. Kiểm tra tích: 3 · 1/2 = 3/2 = c/a.

#### Ví dụ 3

Mã: `D-E07-M3-ORIG01-EX-03`

**Đề bài**

Lập phương trình bậc hai có hai nghiệm với tổng S = 5 và tích P = 6. Nộp dạng x^2 + bx + c = 0.

**Lời giải**

S² − 4P = 25 − 24 = 1 ≥ 0 nên hai số tồn tại. Chúng là nghiệm của x² − Sx + P = 0, tức x² − 5x + 6 = 0.

## E08 — Giải hệ bậc nhất bằng thế

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `E08-explanation`

Giải hệ bằng thế: rút một ẩn từ phương trình thuận tiện, thế biểu thức đó vào phương trình còn lại, giải ẩn thứ nhất rồi thế ngược để tìm ẩn còn lại. Cuối cùng kiểm tra cặp nghiệm trong cả hai phương trình.

### Gợi ý

**Mức 1** — `E08-hint-1`

Phương trình nào thuận tiện hơn để biểu diễn một ẩn theo ẩn còn lại?

**Mức 2** — `E08-hint-2`

Thế biểu thức vừa tìm vào phương trình kia để còn một ẩn.

**Mức 3** — `E08-hint-3`

Sau khi tìm một ẩn, thế ngược và thử cặp giá trị vào cả hai dòng của hệ.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E08-M1-ORIG02-EX-01`

**Đề bài**

Giải hệ 5x−y=13; 2x+3y=12 bằng phép biến đổi tương đương.

**Lời giải**

Từ 5x−y=13 suy ra y=5x−13. Thế vào 2x+3y=12, được 17x=51 nên x=3; thế ngược được y=2. Cặp (3,2) thỏa cả hai phương trình.

#### Ví dụ 2

Mã: `D-E08-M1-ORIG02-EX-02`

**Đề bài**

Giải hệ x−2y=−5; 4x+y=7 và kiểm tra nghiệm trong cả hai phương trình.

**Lời giải**

Từ x−2y=−5 suy ra x=2y−5. Thế vào 4x+y=7: 4(2y−5)+y=7 nên 9y=27, y=3 và x=1. Kiểm tra: 1−2·3=−5 và 4·1+3=7, nên cặp (1,3) thỏa cả hai phương trình.

#### Ví dụ 3

Mã: `D-E08-M1-ORIG02-EX-03`

**Đề bài**

Giải hệ 3x+2y=18; 5x−y=17; viết cặp nghiệm theo thứ tự (x,y).

**Lời giải**

Từ 5x−y=17 suy ra y=5x−17. Thế vào 3x+2y=18, được 13x=52 nên x=4; thế ngược được y=3. Cặp (4,3) thỏa cả hai phương trình.

## E09 — Giải hệ bậc nhất bằng cộng đại số

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `E09-explanation`

Nhân từng phương trình với một số khác 0 để tạo hệ số đối nhau. Cộng hai hàng để khử một ẩn, rồi tìm ẩn còn lại và kiểm tra cả hai phương trình.

### Gợi ý

**Mức 1** — `E09-hint-1`

Có cặp hệ số của cùng một ẩn đã đối nhau hoặc bằng nhau chưa?

**Mức 2** — `E09-hint-2`

Chọn hai hệ số nhân sao cho tổng hệ số của một ẩn bằng 0.

**Mức 3** — `E09-hint-3`

Giải hàng thu được, thế lại để tìm ẩn còn lại, rồi kiểm tra nghiệm trên cả hai hàng gốc.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E09-M2-ORIG02-EX-01`

**Đề bài**

Giải hệ 5*x+1*y=17;-2*x-1*y=-5 bằng cộng đại số. Nộp hai hệ số nhân m,n và cặp nghiệm (x,y), ngăn bằng dấu chấm phẩy.

**Lời giải**

Cộng hai hàng với hệ số nhân 1 và 1 để được 3x = 12. Thế x = 4 vào hàng đầu thì y = −3. Cặp (4, −3) thỏa cả hai hàng.

#### Ví dụ 2

Mã: `D-E09-M2-ORIG02-EX-02`

**Đề bài**

Giải hệ 2*x-3*y=-8;2*x+5*y=8 bằng cộng đại số. Nộp hai hệ số nhân m,n và nghiệm (x,y). Dùng hệ số âm để biểu diễn phép trừ.

**Lời giải**

Lấy hàng đầu trừ hàng sau, tương ứng hệ số 1 và −1. Kết quả −8y = −16 cho y = 2. Thế vào hàng đầu để có x = −1.

#### Ví dụ 3

Mã: `D-E09-M2-ORIG02-EX-03`

**Đề bài**

Giải hệ 3*x+2*y=11;4*x-5*y=7 bằng cộng đại số. Nộp hai hệ số nhân m,n và cặp nghiệm (x,y), ngăn bằng dấu chấm phẩy.

**Lời giải**

Nhân hàng đầu với 5 và hàng sau với 2. Cộng để khử y và được 23x = 69. Thế x = 3 vào hàng đầu thì y = 1.

## E10 — Bất phương trình bậc nhất và quy tắc đổi chiều

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `E10-explanation`

Giải bất phương trình bậc nhất giống giải phương trình: chuyển vế thì đổi dấu hạng tử, cộng trừ cùng một số ở hai vế. Khác biệt: khi nhân hoặc chia hai vế cho một số âm, phải đổi chiều bất phương trình; với số dương thì giữ nguyên chiều.

### Gợi ý

**Mức 1** — `E10-hint-1`

Sau khi gom các hạng tử chứa x về một vế, hệ số của x là số dương hay số âm?

**Mức 2** — `E10-hint-2`

Chuyển vế thì đổi dấu hạng tử; chia hai vế cho hệ số của x, và nếu hệ số âm thì đổi chiều dấu bất phương trình.

**Mức 3** — `E10-hint-3`

Thử lại bằng một giá trị cụ thể thuộc tập nghiệm em vừa tìm.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-E10-M3-ORIG01-EX-01`

**Đề bài**

Giải bất phương trình 3x + 4 > 19. Nộp nghiệm dạng x < số, x > số, x <= số hoặc x >= số.

**Lời giải**

Trừ 4 ở hai vế: 3x > 15. Chia hai vế cho 3 là số dương nên giữ chiều: x > 5.

#### Ví dụ 2

Mã: `D-E10-M3-ORIG01-EX-02`

**Đề bài**

Giải bất phương trình −2x + 5 > 11. Nộp nghiệm dạng x < số, x > số, x <= số hoặc x >= số.

**Lời giải**

Trừ 5 ở hai vế: −2x > 6. Chia hai vế cho −2 là số âm nên đổi chiều: x < −3.

#### Ví dụ 3

Mã: `D-E10-M3-ORIG01-EX-03`

**Đề bài**

Giải bất phương trình 3(x + 2) ≤ 5x − 4. Nộp nghiệm dạng x < số, x > số, x <= số hoặc x >= số.

**Lời giải**

Khai triển: 3x + 6 ≤ 5x − 4. Gom về vế trái: −2x ≤ −10. Chia cho −2 và đổi chiều: x ≥ 5.

## F01 — Khái niệm hàm số và giá trị hàm

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `F01-explanation`

Tính giá trị hàm bằng cách thay giá trị đầu vào vào mọi vị trí của biến, đặt ngoặc khi thay số âm, rồi thực hiện phép tính theo đúng thứ tự.

### Gợi ý

**Mức 1** — `F01-hint-1`

Giá trị đầu vào cần thay vào vị trí nào trong công thức?

**Mức 2** — `F01-hint-2`

Thay đồng thời mọi biến và giữ ngoặc quanh số âm trước khi bình phương hoặc nhân.

**Mức 3** — `F01-hint-3`

Thực hiện lũy thừa trước, rồi nhân/chia, cuối cùng cộng/trừ.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F01-M1-ORIG02-EX-01`

**Đề bài**

Cho f(x)=4x+9 tại x=−3, tính giá trị hàm tại đầu vào đã cho.

**Lời giải**

Thay x=−3: 4(−3)+9=−12+9=−3.

#### Ví dụ 2

Mã: `D-F01-M1-ORIG02-EX-02`

**Đề bài**

Cho f(x)=5x²−3x+2 tại x=−1, tính giá trị hàm.

**Lời giải**

Thay x=−1 rồi tính theo thứ tự: 5(−1)²−3(−1)+2=5+3+2=10.

#### Ví dụ 3

Mã: `D-F01-M1-ORIG02-EX-03`

**Đề bài**

Cho f(x)=2x²−5x+1 tạis x=−2, tính giá trị hàm.

**Lời giải**

Thay x=−2: 2×4−5(−2)+1=8+10+1=19.

## F02 — Tập xác định

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `F02-explanation`

Mẫu số khác 0 và biểu thức dưới căn bậc hai không âm. Tập xác định là tập giá trị thực đáp ứng mọi điều kiện tại vị trí tương ứng.

### Gợi ý

**Mức 1** — `F02-hint-1`

Biểu thức nằm ở mẫu hay dưới dấu căn?

**Mức 2** — `F02-hint-2`

Viết điều kiện mẫu khác 0 hoặc biểu thức dưới căn không âm.

**Mức 3** — `F02-hint-3`

Kiểm tra đầu mút có được lấy hay loại sau khi giải điều kiện.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F02-M2-ORIG02-EX-01`

**Đề bài**

Tìm tập xác định thực của f(x)=1/(5x−16). Viết R∖{giá trị loại}.

**Lời giải**

Mẫu số 5x − 16 phải khác 0. Nó bằng 0 tại x = 16/5, nên tập xác định gồm mọi số thực trừ 16/5.

#### Ví dụ 2

Mã: `D-F02-M2-ORIG02-EX-02`

**Đề bài**

Tìm tập xác định thực của f(x)=√(8x+17). Viết dưới dạng khoảng.

**Lời giải**

Biểu thức dưới căn phải không âm. Giải 8x + 17 ≥ 0 được x ≥ −17/8. Lấy cả đầu mút, vì căn của 0 xác định.

#### Ví dụ 3

Mã: `D-F02-M2-ORIG02-EX-03`

**Đề bài**

Tìm tập xác định thực của f(x)=√(23−6x). Viết dưới dạng khoảng.

**Lời giải**

Từ 23 − 6x ≥ 0 suy ra −6x ≥ −23. Chia cho −6 thì đổi chiều, được x ≤ 23/6. Lấy cả đầu mút.

## F03 — Hệ số góc và giá trị ban đầu của hàm bậc nhất

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `F03-explanation`

Hàm bậc nhất y = ax + b (a ≠ 0) có hệ số góc a: khi x tăng 1 đơn vị thì y thay đổi a đơn vị. Giá trị ban đầu b là giá trị của y khi x = 0, cũng là tung độ giao điểm của đồ thị với trục tung. Biết hai điểm thì a bằng độ chênh của y chia độ chênh của x.

### Gợi ý

**Mức 1** — `F03-hint-1`

Số nào nhân với x, và số nào là giá trị của y khi x = 0?

**Mức 2** — `F03-hint-2`

Viết lại hàm số theo đúng thứ tự y = ax + b trước khi đọc hệ số; khi biết điểm, thay tọa độ vào để tìm hệ số còn thiếu.

**Mức 3** — `F03-hint-3`

Với hai điểm, tính độ chênh của y chia độ chênh của x theo cùng một thứ tự điểm, rồi thay một điểm để tìm b.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F03-M3-ORIG01-EX-01`

**Đề bài**

Cho hàm số y = 4 − 3x. Xác định hệ số góc a và giá trị ban đầu b. Nộp dạng a=...; b=....

**Lời giải**

Viết lại theo thứ tự y = −3x + 4. Số nhân với x là −3 nên a = −3; khi x = 0 thì y = 4 nên b = 4.

#### Ví dụ 2

Mã: `D-F03-M3-ORIG01-EX-02`

**Đề bài**

Hàm số y = ax + b có hệ số góc 4 và đồ thị đi qua điểm (1; 7). Tìm a và b. Nộp dạng a=...; b=....

**Lời giải**

a = 4. Thay x = 1, y = 7 vào y = 4x + b: 7 = 4 + b nên b = 3.

#### Ví dụ 3

Mã: `D-F03-M3-ORIG01-EX-03`

**Đề bài**

Hàm số y = ax + b có đồ thị đi qua hai điểm (0; −5) và (4; 3). Tìm a và b. Nộp dạng a=...; b=....

**Lời giải**

a = (3 − (−5)) : (4 − 0) = 8 : 4 = 2. Điểm (0; −5) nằm trên trục tung nên b = −5.

## F04 — Nghiệm và dấu hàm bậc nhất

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `F04-explanation`

Với hàm bậc nhất f(x)=ax+b (a≠0), nghiệm là x=−b/a. Khi a dương, hàm âm ở bên trái nghiệm và dương ở bên phải; khi a âm, hai khoảng đổi vị trí.

### Gợi ý

**Mức 1** — `F04-hint-1`

Giao điểm với trục hoành xảy ra khi giá trị hàm bằng bao nhiêu?

**Mức 2** — `F04-hint-2`

Tìm nghiệm trước; dấu của hệ số góc cho biết hàm tăng hay giảm.

**Mức 3** — `F04-hint-3`

Chọn một giá trị thử ở mỗi phía của nghiệm để xác nhận khoảng dương và khoảng âm.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F04-M1-ORIG02-EX-01`

**Trạng thái: lời giải bổ sung đã kiểm tra đáp án bằng máy, chờ người duyệt.**

**Đề bài**

Với f(x)=3x−21, tìm nghiệm và xét dấu hàm số.

**Lời giải**

Giải f(x) = 0: 3x − 21 = 0 tương đương 3x = 21, nên x = 7. Viết f(x) = 3(x − 7). Vì 3 > 0, dấu của f(x) là dấu của x − 7: f(x) < 0 khi x < 7; f(x) = 0 khi x = 7; f(x) > 0 khi x > 7. Kết luận: nghiệm là 7, khoảng âm là (−∞; 7), khoảng dương là (7; +∞).

#### Ví dụ 2

Mã: `D-F04-M1-ORIG02-EX-02`

**Trạng thái: lời giải bổ sung đã kiểm tra đáp án bằng máy, chờ người duyệt.**

**Đề bài**

Với f(x)=−2x+18, tìm nghiệm và xét dấu hàm số.

**Lời giải**

Giải f(x) = 0: −2x + 18 = 0 tương đương −2x = −18, nên x = 9. Viết f(x) = −2(x − 9). Khi x < 9, x − 9 âm nên f(x) dương; tại x = 9, f(x) = 0; khi x > 9, x − 9 dương nên f(x) âm. Kết luận: nghiệm là 9, khoảng dương là (−∞; 9), khoảng âm là (9; +∞).

#### Ví dụ 3

Mã: `D-F04-M1-ORIG02-EX-03`

**Trạng thái: lời giải bổ sung đã kiểm tra đáp án bằng máy, chờ người duyệt.**

**Đề bài**

Với f(x)=⅔x+4, tìm nghiệm và viết các khoảng dấu.

**Lời giải**

Giải f(x) = 0: (2/3)x + 4 = 0 tương đương (2/3)x = −4. Nhân hai vế với 3/2, được x = −6. Viết f(x) = (2/3)(x + 6). Vì 2/3 > 0, f(x) < 0 khi x < −6; f(x) = 0 khi x = −6; f(x) > 0 khi x > −6. Kết luận: nghiệm là −6, khoảng âm là (−∞; −6), khoảng dương là (−6; +∞).

## F05 — Đỉnh và trục đối xứng của hàm bậc hai

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `F05-explanation`

Parabol y = ax² + bx + c có hoành độ đỉnh −b/(2a). Từ dạng y = a(x − h)² + k có thể đọc ngay đỉnh (h,k). Trục đối xứng là đường thẳng đứng qua đỉnh.

### Gợi ý

**Mức 1** — `F05-hint-1`

Đề yêu cầu tọa độ đỉnh hay phương trình một đường thẳng?

**Mức 2** — `F05-hint-2`

Với dạng hoàn thành bình phương, tìm giá trị x làm phần bình phương bằng 0. Với dạng khai triển, dùng −b/(2a).

**Mức 3** — `F05-hint-3`

Nếu cần tọa độ đỉnh, tính thêm giá trị hàm tại hoành độ đã tìm. Nếu cần trục, viết phương trình đường thẳng đứng đi qua hoành độ đó.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F05-M2-ORIG02-EX-01`

**Đề bài**

Tìm tọa độ đỉnh của y = -2*(x-5)*(x-5)+19. Nộp cặp (hoành độ,tung độ).

**Lời giải**

Bình phương (x − 5)² bằng 0 tại x = 5 và dương ở các x khác. Vì hệ số −2 âm, hàm đạt giá trị lớn nhất 19 tại x = 5. Đỉnh là (5, 19).

#### Ví dụ 2

Mã: `D-F05-M2-ORIG02-EX-02`

**Đề bài**

Tìm phương trình trục đối xứng của y = 6*x*x-15*x-7. Nộp phương trình dạng x = số.

**Lời giải**

Hệ số a = 6, b = −15 nên hoành độ đỉnh là 15/12 = 5/4. Trục là đường thẳng đứng x = 5/4.

#### Ví dụ 3

Mã: `D-F05-M2-ORIG02-EX-03`

**Đề bài**

Tìm phương trình trục đối xứng của y = -4*x*x+24*x+13. Nộp phương trình dạng x = số.

**Lời giải**

Hệ số a = −4, b = 24 nên hoành độ đỉnh là −24/(−8) = 3. Đường thẳng đứng qua đỉnh có phương trình x = 3.

## F06 — Khoảng đồng biến/nghịch biến của hàm bậc hai

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `F06-explanation`

Hàm số y = ax² + bx + c có đỉnh tại hoành độ h = −b/(2a). Nếu a > 0, hàm nghịch biến trên (−∞; h) và đồng biến trên (h; +∞). Nếu a < 0 thì ngược lại: đồng biến trên (−∞; h) và nghịch biến trên (h; +∞).

### Gợi ý

**Mức 1** — `F06-hint-1`

Hệ số a dương hay âm, và parabol quay bề lõm lên hay xuống?

**Mức 2** — `F06-hint-2`

Tính hoành độ đỉnh bằng −b chia cho 2a, chú ý dấu của b.

**Mức 3** — `F06-hint-3`

Chia trục số tại hoành độ đỉnh, rồi dựa vào dấu của a để biết bên nào tăng, bên nào giảm.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F06-M3-ORIG01-EX-01`

**Đề bài**

Tìm khoảng đồng biến và nghịch biến của hàm số y = x² − 2x − 3. Nộp dạng: nghịch biến trên (-inf; h), đồng biến trên (h; +inf), hoặc ngược lại.

**Lời giải**

a = 1 > 0, đỉnh tại h = −(−2)/(2 · 1) = 1. Parabol quay lên nên hàm nghịch biến trên (−∞; 1) và đồng biến trên (1; +∞).

#### Ví dụ 2

Mã: `D-F06-M3-ORIG01-EX-02`

**Đề bài**

Tìm khoảng đồng biến và nghịch biến của hàm số y = −x² − 8x. Nộp dạng: nghịch biến trên (-inf; h), đồng biến trên (h; +inf), hoặc ngược lại.

**Lời giải**

a = −1 < 0, đỉnh tại h = −(−8)/(2 · (−1)) = −4. Parabol quay xuống nên hàm đồng biến trên (−∞; −4) và nghịch biến trên (−4; +∞).

#### Ví dụ 3

Mã: `D-F06-M3-ORIG01-EX-03`

**Đề bài**

Tìm khoảng đồng biến và nghịch biến của hàm số y = 2x² + 5x − 1. Nộp dạng: nghịch biến trên (-inf; h), đồng biến trên (h; +inf), hoặc ngược lại.

**Lời giải**

a = 2 > 0, h = −5/(2 · 2) = −5/4. Hàm nghịch biến trên (−∞; −5/4) và đồng biến trên (−5/4; +∞).

## F07 — Dấu tam thức bậc hai và bất phương trình bậc hai

Phụ trách nội dung: Member 1.

### Giải thích

Mã: `F07-explanation`

Dấu của tam thức bậc hai phụ thuộc hệ số a và nghiệm thực. Với hai nghiệm phân biệt, dấu ở ngoài khoảng giữa hai nghiệm cùng dấu a, còn dấu ở giữa trái dấu a. Với nghiệm kép hoặc không có nghiệm thực, tam thức không đổi dấu ngoài điểm nghiệm kép.

### Gợi ý

**Mức 1** — `F07-hint-1`

Tính biệt thức để biết tam thức có bao nhiêu nghiệm thực.

**Mức 2** — `F07-hint-2`

Sắp xếp các nghiệm rồi dùng dấu hệ số bậc hai để xác định dấu ở ngoài và trong các khoảng.

**Mức 3** — `F07-hint-3`

Kiểm tra điểm nghiệm có được lấy vào tập nghiệm hay không tùy dấu bất đẳng thức là nghiêm hay không nghiêm.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F07-M1-ORIG02-EX-01`

**Đề bài**

Lập bảng dấu cho tam thức x²−2x−8.

**Lời giải**

Phân tích x²−2x−8=(x−4)(x+2), nên hai nghiệm là −2 và 4. Hệ số bậc hai dương nên tam thức dương ngoài khoảng giữa hai nghiệm và âm ở trong khoảng đó.

#### Ví dụ 2

Mã: `D-F07-M1-ORIG02-EX-02`

**Đề bài**

Giải bất phương trình x²−9>0.

**Lời giải**

Hai nghiệm của x²−9 là −3 và 3. Hệ số đầu dương nên biểu thức dương ở ngoài khoảng giữa hai nghiệm; vì bất đẳng thức nghiêm, hai đầu mút không được lấy.

#### Ví dụ 3

Mã: `D-F07-M1-ORIG02-EX-03`

**Đề bài**

Xét dấu hoặc giải bất phương trình x²+2x+1≤0.

**Lời giải**

Biểu thức là (x+1)². Nó không âm với mọi x và bằng 0 tại x=−1, nên điều kiện không dương chỉ nhận điểm đó.

## F08 — Hàm số mũ và quy tắc lũy thừa với điều kiện áp dụng

Phụ trách nội dung: Member 2.

### Giải thích

Mã: `F08-explanation`

Hàm số mũ y = a^x có cơ số a dương, khác 1 và tập xác định là tập số thực. Với một cơ số hợp lệ, cộng số mũ khi nhân, trừ số mũ khi chia và nhân các số mũ khi lấy lũy thừa của một lũy thừa.

### Gợi ý

**Mức 1** — `F08-hint-1`

Cơ số có dương và khác 1 không?

**Mức 2** — `F08-hint-2`

Bài này thuộc tích, thương, lũy thừa của lũy thừa hay kiểm tra điều kiện cơ số?

**Mức 3** — `F08-hint-3`

Với cơ số hợp lệ, biểu thức a^x xác định với mọi x thực. Kiểm tra số mũ âm bằng quy tắc nghịch đảo.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F08-M2-ORIG02-EX-01`

**Đề bài**

Rút gọn 5⁻¹ · 5³ thành một lũy thừa, tính chính xác và ghi tập xác định của hàm y = a^x với cùng cơ số. Nộp dạng cơ số^số mũ = giá trị; tập xác định.

**Lời giải**

Cộng số mũ −1 và 3 được 2, nên tích là 5² = 25. Cơ số 5 dương và khác 1 nên tập xác định của y = 5^x là R.

#### Ví dụ 2

Mã: `D-F08-M2-ORIG02-EX-02`

**Đề bài**

Rút gọn 2⁰ / 2³ thành một lũy thừa, tính chính xác và ghi tập xác định của hàm y = a^x với cùng cơ số. Nộp dạng cơ số^số mũ = giá trị; tập xác định.

**Lời giải**

Lấy số mũ ở tử 0 trừ số mũ ở mẫu 3, được −3. Vậy thương là 2⁻³ = 1/8, và y = 2^x xác định trên R.

#### Ví dụ 3

Mã: `D-F08-M2-ORIG02-EX-03`

**Đề bài**

Rút gọn ((1/2)²)⁻² và ghi tập xác định của hàm y = (1/2)^x. Nộp dạng cơ số^số mũ = giá trị; tập xác định.

**Lời giải**

Nhân số mũ 2 với −2 được −4. Khi lấy lũy thừa âm, (1/2)⁻⁴ = 2⁴ = 16. Cơ số 1/2 dương và khác 1 nên tập xác định là R.

## F09 — Logarit và quy tắc logarit

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `F09-explanation`

Với a > 0, a ≠ 1 và b > 0, log_a b là số mũ c sao cho a^c = b. Với các số dương M, N: log_a M + log_a N = log_a (MN) và log_a M − log_a N = log_a (M/N). Logarit chỉ xác định khi cơ số dương khác 1 và biểu thức dưới logarit dương.

### Gợi ý

**Mức 1** — `F09-hint-1`

Cơ số là bao nhiêu, và các số dưới logarit có dương không?

**Mức 2** — `F09-hint-2`

Với tổng hoặc hiệu hai logarit cùng cơ số, gộp thành logarit của tích hoặc của thương trước khi tính.

**Mức 3** — `F09-hint-3`

Viết số dưới logarit thành một lũy thừa của cơ số; số mũ đó là giá trị cần tìm.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F09-M3-ORIG01-EX-01`

**Đề bài**

Tính chính xác log₅ 125. Nộp một số.

**Lời giải**

125 = 5 · 5 · 5 = 5³ nên log₅ 125 = 3.

#### Ví dụ 2

Mã: `D-F09-M3-ORIG01-EX-02`

**Đề bài**

Tính chính xác log₃ 6 + log₃ (9/2). Nộp một số.

**Lời giải**

Gộp thành log₃ (6 · 9/2) = log₃ 27. Vì 27 = 3³ nên kết quả là 3.

#### Ví dụ 3

Mã: `D-F09-M3-ORIG01-EX-03`

**Đề bài**

Tính chính xác log₂ 48 − log₂ 3. Nộp một số.

**Lời giải**

Gộp thành log₂ (48 : 3) = log₂ 16. Vì 16 = 2⁴ nên kết quả là 4.

## F10 — Phương trình mũ/logarit cơ bản

Phụ trách nội dung: Member 3.

### Giải thích

Mã: `F10-explanation`

Phương trình mũ cơ bản: viết hai vế thành lũy thừa cùng một cơ số a (a > 0, a ≠ 1), rồi cho hai số mũ bằng nhau. Phương trình log_a A = c tương đương A = a^c; biểu thức A khi đó bằng a^c nên luôn dương, thỏa điều kiện xác định.

### Gợi ý

**Mức 1** — `F10-hint-1`

Hai vế có viết được thành lũy thừa của cùng một cơ số không, hay phương trình có dạng logarit bằng một số?

**Mức 2** — `F10-hint-2`

Đưa về cùng cơ số rồi cho hai số mũ bằng nhau; với logarit, dùng định nghĩa để bỏ logarit.

**Mức 3** — `F10-hint-3`

Giải phương trình bậc nhất vừa nhận được, rồi thay nghiệm vào phương trình ban đầu để kiểm tra.

### Ví dụ có lời giải

#### Ví dụ 1

Mã: `D-F10-M3-ORIG01-EX-01`

**Đề bài**

Giải phương trình 5^(x − 2) = 125. Nộp dạng x=....

**Lời giải**

125 = 5³ nên 5^(x − 2) = 5³. Hai số mũ bằng nhau: x − 2 = 3, vậy x = 5.

#### Ví dụ 2

Mã: `D-F10-M3-ORIG01-EX-02`

**Đề bài**

Giải phương trình 8^x = 16. Nộp dạng x=....

**Lời giải**

8 = 2³ và 16 = 2⁴ nên 2^(3x) = 2⁴. Vậy 3x = 4, x = 4/3.

#### Ví dụ 3

Mã: `D-F10-M3-ORIG01-EX-03`

**Đề bài**

Giải phương trình log₅(3x + 1) = 2. Nộp dạng x=....

**Lời giải**

Theo định nghĩa: 3x + 1 = 5² = 25, nên 3x = 24, x = 8. Khi đó 3x + 1 = 25 > 0 nên thỏa điều kiện.
