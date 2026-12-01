# Tiếp nhận 27 concept của Member 1 và Member 3

Gói `intake.json` chứa 13 concept của Member 1 và 14 concept của Member 3. Gói ghi nguồn và vai trò reviewer theo workboard, gồm 162 bài, 81 ví dụ có lời giải và 81 mẫu lỗi. Bốn bài phân tích nhân tử A06 dùng `special_factoring`, còn hai bài khai triển A06 dùng `polynomial`.

## Trạng thái trên web

Ngày 30/11/2026, người dùng xác nhận cả nhóm đã duyệt 27 pack và yêu cầu mở luyện tập. [Hồ sơ duyệt](reviews.json) ghi nhận xác nhận cấp nhóm và ghim đúng hash từng pack, đề bài và lời giải mẫu. Bản chạy cục bộ đã mở **40 concept với 240 bài**. Snapshot hiện hành `KB-b4b1a28bd0c36a745b5fe065b3483f37ba5013628aa46151a927a3dde0ef2dec` có **280 đoạn KB**, đã thay 8 lời giải bổ sung theo [xác nhận duyệt của người dùng](../../team-kb-completion-approval.v1.json). [Bản đọc hiện hành](../../../kb/team-approved-v1/knowledge.md) có đủ 40 giải thích, 120 gợi ý và 120 ví dụ có lời giải. Chủ đề phương trình legacy được liệt kê riêng.

## Xuất bản pack đã duyệt

Với một lô mới, dùng [mẫu review](reviews.template.json) để đối chiếu cấu trúc hồ sơ. Mỗi mục cần giữ hai mã băm và ghi ID, người, thời điểm, quyết định, checklist và nhận xét thực tế. `material_sha256` ghim cả đề lẫn lời giải dùng trong KB. API khóa mở phiên với pack đang chờ duyệt.

Khi cập nhật môi trường đã có PostgreSQL/pgvector và mô hình embedding cục bộ, chạy từ thư mục gốc.

```powershell
$env:PYTHONPATH = 'backend'
python scripts/authoring/build_team_intake.py --check
python -m app.manage bootstrap
python scripts/kb/sync_kb.py sync --source team-v1 --dry-run
python scripts/kb/sync_kb.py sync --source team-v1 --activate
```

Khởi động lại backend để nạp hồ sơ mới. Snapshot mới giữ version nguồn của từng pack và các phiên cũ giữ snapshot đã ghim. Khi đủ hồ sơ duyệt, catalog sẽ có 240 bài và KB có 280 đoạn cho 40 concept. Benchmark RQ3 đã lưu vẫn dùng bộ 13 concept và snapshot nghiên cứu tương ứng.
