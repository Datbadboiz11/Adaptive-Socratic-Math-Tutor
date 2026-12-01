# Đánh giá retrieval

Ngày 01/12/2026, phạm vi dev toàn nhóm dùng snapshot 40 concept, 280 đoạn KB và 200 truy vấn. Hồ sơ lưu độ phủ, xếp hạng, nhãn kỹ thuật và hai phiếu gán nhãn cho người chấm. Đọc [kết quả 40 concept](../../docs/implementation/member2/part6/team40-dev-2026-12-01/report.md) và [cách chạy lại](stage6/README.md#chạy-đánh-giá-dev-trên-40-concept).

**Chặng 6, 27/11/2026:** đã hoàn tất pipeline/dev local, có so metadata/semantic, cold/warm cache, bootstrap theo concept, EXPLAIN và 104 cặp Full/No-RAG. Đọc [phương pháp](stage6/README.md) và [bàn giao cùng kết quả](../../docs/implementation/member2/part6/README.md). Đầu ra dev không thay thế nhãn/test độc lập hoặc human ratings.

**Chặng 5, mốc ngày 26/11/2026:** gói 13 concept có 156 query dev, 195 judgment chưa chấm và pilot 26 query. Bộ 40 concept ở trên dùng snapshot toàn nhóm đã tiếp nhận thêm 27 pack. Bộ `coverage40.v1` vẫn ghi mốc khởi tạo với corpus 13 concept. [Gói 13 concept](stage5/member2-13.v1/manifest.json) · [Pilot](stage5/member2-13.v1/pilot-review.md) · [Hướng dẫn gán nhãn](stage5/ANNOTATION_GUIDE.md)

Bộ [member2-13.v1](dev/member2-13.v1/README.md) hiện có 91 document, 104 query và 169 judgment, phủ đủ 13 concept Member 2 được duyệt. Nhãn dev dùng để kiểm tra kỹ thuật; chưa phải human gold hoặc kết quả RQ3 cuối.

Các bộ file riêng trước đây đã bị loại bỏ theo yêu cầu của người dùng. Runner và fixture hiện hành không đọc lại các snapshot đó.

Kiểm source, publication, schema và benchmark:

```powershell
python scripts/checks/check_stage3_kb.py
python scripts/kb/build_member2_stage3_assets.py --check
```

Nghiệm thu với PostgreSQL/pgvector và model embedding cục bộ:

```powershell
python scripts/checks/check_stage3_kb.py --workspace-local --real-db
```

Checker tạo schema riêng, đối soát serving trước/sau và lưu kết quả mới trong `artifacts/stage3-validation/<run-id>/acceptance.json`. Không kích hoạt snapshot thử nghiệm trên namespace đang phục vụ. Chuẩn bị weights theo [runbook KB](../../content/kb/README.md); không cần API key để chạy embedding cục bộ.

`metrics.py` tính Recall/Hit/nDCG và xử lý query không có tài liệu liên quan. `pgvector_dev.py` giữ store nghiên cứu draft để kiểm transaction, checksum và metadata; test dùng fixture synthetic dựng trong bộ nhớ từ canonical data. Không coi những fixture này là nội dung được người duyệt.
