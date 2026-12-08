# Agent trên web, bản v1

**Trạng thái:** code và test xong (5/12/2026). Test không DB ở `tests/test_agent_web_runtime.py`, test qua API và PostgreSQL ở `tests/test_agent_web_db.py` (cần `RUN_DB_TESTS=1`). Chưa thử bằng trình duyệt.
**Liên quan:** `backend/app/agent_runtime.py`, `backend/app/tutor_service.py`, `backend/app/sessions.py`; [pedagogical-decision.v1.md](pedagogical-decision.v1.md) §6 (gate), [llm-agent.v1.md](llm-agent.v1.md).

## 1. Phạm vi

Agent quyết định lượt nộp bài và xin gợi ý trên bài đã duyệt (40 concept, mỗi concept 6 bài). Web giữ việc chấm bài, ghi bằng chứng BKT, giao nội dung KB và idempotency. Chế độ theo `TUTOR_AGENT` (`llm`, `rule`, `off`); model theo `AGENT_MODEL` (quyết định) và `OPENAI_MODEL` (câu trả lời).

Từ bản này Agent dùng KG trên web: ôn kiến thức nền (`backtrack`), quay lại bài gốc (`return_to_parent`) và chuyển concept (`advance_concept`). Trước đó phiên web gắn một chủ đề và context của Agent bị bỏ cạnh KG.

Từ 7/12/2026, trước khi Agent đọc kết quả chấm, bài có dòng lẫn chữ và phép tính được tách bằng LLM extraction rồi chấm lại (`TUTOR_EXTRACTION`, xem [llm-extraction §12](../extraction/llm-extraction.v1.md#12-bản-dùng-chung-cho-mọi-dạng-bài-trên-web-7122026)). Agent nhận kết quả đã chấm lại, với số bước sai theo dòng học sinh viết.

## 2. Context Agent nhận mỗi lượt

| Trường (`agent_context`) | Nguồn | Dùng để |
|---|---|---|
| `session_problem_ids` | các bài đã giao trong phiên | `ApprovedTools(exclude=..., spread=True)` bỏ các bài này trước khi cắt danh sách bài |
| `masteries` | mọi dòng `knowledge_states` của học sinh | `sync` đặt mastery của mọi skill, kể cả skill nền và skill của concept kế tiếp |
| `parameters` | `progress.parameters_for` của skill đích, theo bộ chấm (`g2-v1` hoặc mặc định) | Agent cập nhật BKT bằng đúng bộ tham số web dùng trong `persist_evidence` |
| `example_problem_ids` | chỉ khi nộp bài ở mức hỗ trợ 4: bài của các chủ đề demo cùng họ hoặc cùng nguồn với bài mẫu đã cho xem trong phiên | nếu bài làm đúng, Agent loại các bài này, để bài kế tiếp kiểm tra chuyển giao thật (thay `transfer_problem_ids` của PR #26) |

Danh sách bài (tối đa 20) gồm mọi bài của concept hiện tại, rồi lần lượt từng bài một của mỗi concept nền (tầng 1) và concept kế tiếp, trừ các bài đã giao. Trước đây danh sách cắt theo thứ tự concept, nên N02 chỉ còn bài của N02, N01, A02, E01 và Agent không thấy N09, concept duy nhất không cần kỹ năng nền khác; học sinh làm đúng hết bài N02 thì bị kết thúc buổi thay vì chuyển concept. Cạnh KG là cạnh đã duyệt (`KGTool()`).

## 3. Đổi bài và đổi concept

Agent không tự đổi bài trên web. Khi Agent chọn `next_problem`, `check_transfer` hoặc `backtrack`, câu trả lời mời học sinh bấm "Thử bài tiếp", không chép đề bài mới. Lượt đó lưu thêm trong `turns.response`:

| Trường | Ý nghĩa |
|---|---|
| `recommended_problem_id` | bài Agent chọn |
| `move` | `review_prerequisite`, `return_to_parent`, `advance_concept`, hoặc `null` khi vẫn trong concept |
| `return_opportunity_id` | chỉ khi quay lại: opportunity của bài gốc |

Khi học sinh bấm "Thử bài tiếp" (`POST /sessions/{id}/next`, hàm `agent_choice`):

1. Có `return_opportunity_id`: mở lại đúng opportunity cũ của bài gốc (giữ bản nháp, mức gợi ý), không tạo lần làm mới.
2. Có `recommended_problem_id`: giao bài đó nếu thuộc một chủ đề đã duyệt và chưa giao trong phiên, kể cả khi khác chủ đề bắt đầu của phiên.
3. Không có: giữ thứ tự mặc định trong chủ đề bắt đầu.

`sessions.topic_id` vẫn là chủ đề bắt đầu. `SessionView.move` cho biết học sinh đến bài hiện tại bằng nước đi nào. Frontend hiện nhãn "Đang ôn kiến thức nền", "Đã quay lại bài gốc" hoặc "Chủ đề mới". Tên chủ đề lấy theo concept của bài hiện tại. `available_next` tính thêm bài Agent chọn ngoài chủ đề.

## 4. Đồng bộ state (`sync`)

Return stack nằm trong checkpoint của Agent (thread `str(session_id)`). Trước mỗi lượt, `sync` khớp state với web:

| Web | Agent đang ở | Xử lý |
|---|---|---|
| bài Agent đã chọn, opportunity mới | bài đó | chỉ cập nhật opportunity |
| bài gốc được mở lại | bài gốc (đã pop khung khi quyết định quay lại) | không đổi |
| vẫn ở bài gốc, học sinh không bấm sang bài ôn | bài ôn, khung của bài gốc trong stack | bỏ nhánh ôn từ khung đó, đặt lại bài gốc |
| bài khác | bài khác | đặt bài của web như trước |

## 5. Luật thêm khi bật KG

- **G32** (`gate-0.8.0`): chỉ chuyển concept khi mọi skill nền khác của concept kế tiếp có `standing = good`. Rule-policy và thực đơn nước đi lọc cùng điều kiện (`mastery.next_concept_open`).
- **Rule-policy theo G30** (`rule-policy-0.8.0`): không đề xuất `backtrack` khi vừa quay lại phiên, hoặc khi lỗi là lỗi thao tác trên skill đích mà bằng chứng về skill nền chỉ là ước lượng thấp. Trước đó trên web, đề xuất này bị gate chặn và lượt rơi về `system_fallback` ("Hệ thống đang trục trặc").

## 6. Lỗi đã sửa cùng đợt

Agent cập nhật BKT bằng bộ tham số mặc định, trong khi web dùng `vn-init-1.0.0` cho bài chấm từng bước. Từ lần làm đúng thứ hai trên cùng một skill, Agent báo `ParameterVersionMismatch` và web lặng lẽ dùng policy cũ. Nay Agent nhận đúng bộ tham số qua `agent_context.parameters`.

## 7. Giới hạn

- Chưa thử bằng trình duyệt; frontend mới qua typecheck và test đơn vị.
- Readiness cần hai lần đúng độc lập gần nhất của skill ghi trong state của Agent. Mastery đồng bộ từ DB không mang lịch sử này, nên học sinh mới vào phiên phải làm đúng hai bài trước khi được chuyển concept, dù mastery cũ đã cao.
- Lỗi thao tác (ví dụ sai dấu) với skill nền chỉ có ước lượng thấp thì không ôn nền (G30). Muốn ôn nền phải có bằng chứng trực tiếp: lỗi quy cho skill nền hoặc câu hỏi kiểm tra chưa đạt.
- Báo cáo phiên gom theo skill; chưa vẽ đường đi giữa các concept.

## 8. Chạy thật với gpt-5-mini (12/2026)

Năm đợt, 94 lượt có Agent qua API web (đăng nhập, tạo phiên, nộp bài, xin gợi ý), trên 12 concept từ lớp 6 đến lớp 11. Mọi lượt do Agent quyết định, không lượt nào rơi về Rule-policy, không lần nào lộ đáp án. Latency mỗi lượt: trung vị 7–10 s, lớn nhất 18,7 s (lượt đầu phiên).

**Ôn kiến thức nền qua KG.** Học sinh có skill nền ước lượng thấp (0,15, 3 observation) làm sai bài của concept sau:

- Chỉ bấm "Xin gợi ý": Agent tăng gợi ý tới mức 4, không ôn nền (N02, F05, F09). Rule-policy trong cùng tình huống ôn nền ở mức 3. Lời dặn có hai dòng cùng áp dụng ("vẫn sai ở mức ≥ 3 thì ôn nền" và "xin giúp thì tăng một mức") và model chọn dòng sau.
- Đã lên mức 3 mà vẫn nộp sai: Agent ôn nền (N02 → N01, F05 → F01), học sinh làm đúng bài ôn, Agent quay lại đúng bài gốc và học sinh làm đúng.

Chưa sửa lời dặn: lần sửa trước (`agent-prompt-0.8.0`) làm kết quả trên bộ có nhãn kém đi, nên muốn đổi thứ tự ưu tiên phải chạy lại bộ đó. Kịch bản demo luồng KG: nền yếu → nộp sai → xin gợi ý tới mức 3 → nộp sai tiếp.

