# Ma trận nghiệm thu danh mục 40 concept

Sinh bằng `python scripts/checks/check_team_readiness.py --write`. Dùng `--check` để đối soát.

Snapshot nội dung đã duyệt `KB-b4b1a28bd0c36a745b5fe065b3483f37ba5013628aa46151a927a3dde0ef2dec`. Nguồn gồm [hồ sơ duyệt 27 pack](../../../content/authoring/batches/team-expansion.v1/reviews.json), [lô Member 2](../../../content/authoring/batches/member2-original.v2/manifest.json) và [manifest KB chung](../../../content/kb/team-approved-v1/manifest.json).

- **40 concept, 240 bài, 280 đoạn KB.** Mỗi concept có ít nhất 3 họ bài, một giải thích, ba gợi ý và ba ví dụ.
- Bộ chấm xác minh đúng 240/240 đáp án tham chiếu và 240/240 chuỗi bước lưu trong pack.
- Bộ chấm xác minh sai 120/120 mẫu lỗi và xác định đúng vị trí bước sai ở 120/120 mẫu. Đây là các ca từ pack biên soạn.
- Cột browser dẫn tới ca đại diện đã lưu trên snapshot Chặng 4. Dấu — nghĩa là hồ sơ đó chưa có ca theo concept. Cần gắn một lượt browser mới với snapshot 40 concept.

| ID | Concept | Soạn / review | Phiên bản pack | Bài/họ/KB | Dạng bài web | Đáp án · chuỗi bước | Sai · đúng vị trí | Browser |
|---|---|---|---|---|---|---|---|---|
| A01 | Thay giá trị vào biểu thức | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `evaluate` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| A02 | Tính phân phối | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `polynomial` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| A03 | Thu gọn hạng tử đồng dạng | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `polynomial` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| A04 | Nhân đơn thức và đa thức | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `polynomial` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| A05 | Bình phương một tổng/hiệu | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `polynomial` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| A06 | Hiệu hai bình phương | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `polynomial`, `special_factoring` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| A07 | Phân tích nhân tử bằng đặt nhân tử chung | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `factored_polynomial` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| A08 | Phân tích nhân tử bằng hằng đẳng thức/nhóm | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `special_factoring` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| A09 | Rút gọn phân thức và điều kiện xác định | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `rational_simplify` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| A10 | Cộng trừ nhân chia phân thức | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `rational_operation` | 6/6 · 6/6 | 3/3 · 3/3 | [26/11](part4/browser-stage4-2026-11-26.json) |
| E01 | Phép biến đổi tương đương và điều kiện | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `linear_equation` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| E02 | Phương trình bậc nhất một ẩn | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `linear_equation` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| E03 | Lập phương trình từ bài toán bằng lời | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `word_equation` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| E04 | Phương trình tích | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `product_equation` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| E05 | Phương trình chứa ẩn ở mẫu | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `rational_equation` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| E06 | Phương trình bậc hai và biệt thức | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `quadratic_roots` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| E07 | Hệ thức Viète cơ bản | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `vieta` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| E08 | Giải hệ bậc nhất bằng thế | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `linear_substitution` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| E09 | Giải hệ bậc nhất bằng cộng đại số | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `linear_elimination` | 6/6 · 6/6 | 3/3 · 3/3 | [26/11](part4/browser-stage4-2026-11-26.json) |
| E10 | Bất phương trình bậc nhất và quy tắc đổi chiều | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `linear_inequality` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| F01 | Khái niệm hàm số và giá trị hàm | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `evaluate` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| F02 | Tập xác định | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `function_domain` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| F03 | Hệ số góc và giá trị ban đầu của hàm bậc nhất | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `slope_intercept` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| F04 | Nghiệm và dấu hàm bậc nhất | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `linear_function_sign` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| F05 | Đỉnh và trục đối xứng của hàm bậc hai | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `quadratic_axis`, `quadratic_vertex` | 6/6 · 6/6 | 3/3 · 3/3 | [26/11](part4/browser-stage4-2026-11-26.json) |
| F06 | Khoảng đồng biến/nghịch biến của hàm bậc hai | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `quadratic_monotonic` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| F07 | Dấu tam thức bậc hai và bất phương trình bậc hai | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `quadratic_sign` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| F08 | Hàm số mũ và quy tắc lũy thừa với điều kiện áp dụng | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `exponent_numeric` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| F09 | Logarit và quy tắc logarit | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `log_value` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| F10 | Phương trình mũ/logarit cơ bản | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `exp_log_equation` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| N01 | Cộng trừ số có dấu | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `numeric` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| N02 | Nhân chia số có dấu | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `numeric` | 6/6 · 6/6 | 3/3 · 3/3 | [26/11](part4/browser-stage4-2026-11-26.json) |
| N03 | Thứ tự phép tính | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `numeric` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| N04 | Phân số tương đương và rút gọn | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `numeric` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| N05 | Quy đồng và so sánh phân số | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `fraction_compare` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| N06 | Cộng trừ phân số | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `numeric` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| N07 | Nhân chia phân số | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `numeric` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| N08 | Chuyển đổi phân số–thập phân–phần trăm | 2 / 3 | `0.4.0-member2-review` | 6/3/7 | `number_conversion` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| N09 | Lũy thừa với số mũ nguyên | 3 / 1 | `0.1.0-member3-review` | 6/3/7 | `exponent_numeric` | 6/6 · 6/6 | 3/3 · 3/3 | — |
| N10 | Căn bậc hai số học | 1 / 2 | `0.2.0-member1-review` | 6/3/7 | `square_root` | 6/6 · 6/6 | 3/3 · 3/3 | — |

## Ca cần đối chiếu với Member 1

Đối chiếu cách ghi bước trong pack với grammar đầu vào và kết quả của bộ chấm. Chạy lại đúng ca sau khi chỉnh nội dung hoặc validator.

| Concept | Ca | Kỳ vọng | Kết quả bộ chấm |
|---|---|---|---|
| — | — | — | Tất cả ca đã khớp |
