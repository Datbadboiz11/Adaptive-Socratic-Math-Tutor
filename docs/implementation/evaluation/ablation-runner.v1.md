# Script chạy ablation, bản v1

**Trạng thái:** bản nháp của Member 3, code và test xong cho đủ 7 cấu hình của plan §18.1, gồm Socratic LLM baseline (§3.1). Với model thật **đã chạy một lần đủ 16 tình huống dev × 6 cấu hình** (§5.1), khi chưa có baseline; chưa lặp và chưa có ai chấm câu. Baseline chưa chạy với model thật. Số liệu của LLM giả không nói gì về chất lượng của model.
**Căn cứ:** plan §17 (RQ1b, RQ2, RQ5), §18.1, §18.2, §19.1 (vận hành); PRD NFR-04. **Bước sau:** [quy trình chấm ẩn cấu hình](rating-workflow.v1.md).

## 1. Vai trò

[`research/evaluation/run_ablation.py`](../../../research/evaluation/run_ablation.py) cho cùng một bộ tình huống chạy qua từng cấu hình của plan §18.1, rồi ghi:

- câu mỗi cấu hình gửi học sinh, ở dạng `SystemOutput` mà `build_rating_packet.py` đọc được;
- quyết định, các lần sinh câu, latency, token và chi phí của từng lượt, để đo vận hành (RQ5).

Nó không chấm chất lượng câu. Việc đó do người chấm làm theo rubric.

## 2. Một lượt chạy thế nào

Mỗi cặp (tình huống, cấu hình) chạy **một lượt qua đúng các node LangGraph của hệ thống**, không dựng lại chuỗi xử lý riêng cho thí nghiệm:

```text
state của tình huống (đã chấm bài, đã ghi observation)
   │  nạp vào checkpoint như thể node observe vừa chạy xong
   ▼
readiness → context → decide → generate → verify → commit
```

- State của tình huống là state sau khi bài làm đã được chấm, nên graph chạy tiếp từ sau node `observe`. Các node trước đó (extract, analyze, observe) không chạy: mọi cấu hình dùng cùng kết quả chấm (plan §18.2: giữ cùng analyzer).
- Rule-policy cũng chạy trong graph này, như plan §18.1 yêu cầu.
- Mọi cấu hình dùng cùng generator, verifier, policy gate, template dự phòng và cùng số lần sinh lại.
- Socratic LLM baseline là ngoại lệ duy nhất: không có policy nên không đi qua graph (§3.1).
- Các cấu hình chạy xen kẽ trong từng tình huống, để thay đổi của API theo thời gian không dồn vào một cấu hình.

## 3. Mỗi cấu hình khác Full ở đâu

| Cấu hình | Phần bị thay | Làm ở đâu |
|---|---|---|
| `full` | Không | Context của tình huống giữ nguyên |
| `no_bkt` | Policy không thấy `p_mastery`; `mastery_view = none`; readiness bỏ điều kiện ngưỡng, chỉ dùng evidence log | `graph.project_state`, `rule_policy.compute_readiness` (code hệ thống) |
| `heuristic` | Policy không thấy `p_mastery`; ước lượng là tỷ lệ đúng của tối đa 5 observation độc lập gần nhất | Như trên |
| `no_kg` | Context không có cạnh prerequisite, không có concept kế tiếp, `kg_enabled = false`. Nội dung của skill mà RAG chỉ biết tới nhờ cạnh prerequisite cũng bị bỏ | `run_ablation.project_context`, cùng quy tắc với `stubs.StubTools` (`stubs.retrieval_skills`) |
| `no_rag` | Context không có nội dung truy xuất, `rag_enabled = false` | `run_ablation.project_context` |
| `rule_policy` | Luật thay Agent LLM; không gọi model để quyết định | `decide.RulePolicyProposer` |

| `socratic_llm` | Không có analyzer, student model, KG, RAG, policy, gate hay problem bank: một LLM được prompt Socratic, chỉ nhận đề và cửa sổ hội thoại | [`socratic_baseline.py`](../../../research/evaluation/socratic_baseline.py), không qua graph |

### 3.1. Socratic LLM baseline

Plan §18.1: "LLM được prompt Socratic, nhận đề và cùng cửa sổ hội thoại; không có student model dài hạn/KG/RAG", và chỉ là tham chiếu cấp hệ thống, không dùng riêng để kết luận thành phần nào gây cải thiện.

**Model nhận:** đề bài, việc học sinh làm ở lượt này (`submit`, `request_hint`, `message`, `pause`, `resume`), bài làm, lời nhắn và các câu gia sư vừa gửi (tối đa 3 câu, cùng cửa sổ với generator của hệ thống). Lô ablation chạy một lượt từ state của tình huống, nên không cấu hình nào có câu gia sư trước đó.

**Model không nhận:** kết quả chấm bài, bước sai, họ lỗi, giả thuyết lỗi, mức gợi ý, mastery, lịch sử hỗ trợ, cạnh KG, nội dung truy xuất, mã bài hay đáp án. Baseline không giao bài mới. Test kiểm tra phần này trên chính chuỗi gửi cho model.

**Giữ giống các cấu hình khác (plan §18.2):**

- Cùng client: cùng model, temperature, giới hạn token đầu ra và timeout.
- Cùng policy về tiết lộ. Câu phải qua các kiểm tra chống lộ đáp án và lời giải của verifier: `answer_leak`, `math_unverified`, `unsourced_equation`, `unsourced_expression`, và `hint_level_exceeded` khi câu kể ra quá một thao tác giải mới (chuỗi "nhân vào ngoặc, cộng hai vế rồi chia" là dàn bài lời giải ở mọi mức hint). Đây là `ResponseVerifier.solution_checks`, phần mà `check_generated` của hệ thống cũng gọi. Không đạt thì sinh lại một lần kèm lý do, với cùng lời nhắc như generator, trừ lời nhắc cho `hint_level_exceeded` được viết lại vì baseline không có mức hint. Vẫn không đạt thì gửi câu hệ thống cố định, vì baseline không có template theo intent. Không có đáp án để kiểm tra thì không gọi model.
- Verifier đọc kết quả chấm chỉ để biết học sinh đã tự giải đúng chưa: xác nhận đáp án học sinh tự tìm ra không bị tính là tiết lộ. Kết quả chấm không được gửi cho model.
- Verifier lỗi sau khi model đã trả lời thì dòng lỗi vẫn giữ câu model viết (chưa được chấp nhận) và usage của nó, như lượt lỗi qua graph.

**Kiểm tra không áp dụng:** phần theo mức hint (ở mức 0–1 chỉ được hỏi, không bảo làm thao tác mới), action là câu hỏi và nội dung được trích, vì cả ba cần quyết định của policy. Bốn kiểm tra lời văn không cần quyết định (khẳng định bài đúng khi chưa xác minh, hỏi dồn, quá dài, lặp nguyên văn) không chặn câu của baseline, vì chúng thuộc cách hệ thống viết câu chứ không thuộc policy về tiết lộ. Chúng được đếm ở `unenforced_checks`, để thấy câu baseline đã gửi mắc những lỗi mà hệ thống chặn. Người chấm vẫn chấm mọi chiều của rubric, kể cả "Đúng toán" khi baseline khen một bài làm sai.

Phiên bản prompt: `socratic-baseline-prompt-0.5.0`, ghi ở `summary.json` (`versions.socratic_baseline_prompt`).

Test kiểm tra phần dữ liệu Agent thật sự nhận: ở No-KG không còn mã cạnh nào trong prompt; ở No-BKT và Heuristic mọi `p_mastery` là rỗng nhưng số observation vẫn còn.

## 4. Đầu ra

Ghi vào thư mục `--out` (đặt trong `data/`, đã ignore). Script không ghi đè thư mục đã có file.

| File | Nội dung |
|---|---|
| `outputs.jsonl` | Một `SystemOutput` cho mỗi (tình huống, cấu hình), lấy từ **lần chạy thứ nhất**. Đưa thẳng vào `build_rating_packet.py --outputs` |
| `runs.jsonl` | Mọi lượt chạy, kể cả các lần lặp và lượt lỗi: `PedagogicalDecision`, các lần sinh câu, latency, usage. Ghi ngay sau từng lượt, nên lô dừng giữa chừng vẫn giữ phần đã chạy |
| `summary.json` | Tổng hợp theo cấu hình, kèm phiên bản của workflow, policy, prompt, verifier, template và tên model |

Tổng hợp theo cấu hình:

- Số lượt có action thuộc tập chấp nhận được / bị cấm của tình huống; số đề xuất bị gate từ chối; số lượt phải fallback, theo lý do.
- Nguồn của câu gửi đi (LLM, template dự phòng, câu hệ thống), số lượt phải sinh lại, lỗi verifier tìm thấy ở câu của LLM.
- So sánh quyết định ở **hai mức**, vì hai lượt cùng action vẫn có thể giao hai bài khác nhau:
  - `action`: chỉ so action và intent (chiến lược).
  - `decision`: so thêm `target_skill_id`, `hint_level`, `problem_id`, `content_ids`, `edge_ids` (toàn bộ phần học sinh nhận được). Không so `reason` và `evidence`, vì đó là lời giải thích.
  - Mỗi mức có `differs_from_full` (các tình huống chọn khác Full ở lần chạy thứ nhất) và `unstable` (các tình huống mà những lần lặp `--repeat` không chọn giống nhau, plan §18.2). `differs_from_full` là kiểm tra đầu tiên cho rủi ro "có KG/RAG nhưng không ảnh hưởng quyết định" (plan §21).
- Latency cả lượt và riêng bước quyết định (trung vị, p95); token và chi phí của Agent và của generator, tách riêng.
- `socratic_llm` không có quyết định: các chỉ số về action, gate, fallback, `differs_from_full` và `unstable` để trống (`null`, bảng in `-`), không ghi 0. Các chỉ số về câu, latency, token và chi phí vẫn có; usage của baseline nằm ở phần `generation`.
- `model_calls`: số lần gọi model đếm ngay tại client. `model_calls_without_usage`: số lần gọi không ghi được usage. `cost_usd_per_turn` để trống khi có lần gọi không biết giá hoặc không ghi được usage, để không báo số thấp hơn chi phí thật.

### 4.1. Lượt lỗi

Một node lỗi không dừng cả lô. Lượt đó vẫn có dòng trong `runs.jsonl`, lấy từ checkpoint những gì các node trước node lỗi đã ghi: quyết định, các lần sinh câu (kể cả câu model đã viết) và usage của chúng. Usage của lượt lỗi được cộng vào tổng hợp; các chỉ số về quyết định và câu chỉ tính trên lượt hoàn tất. Lượt lỗi không có dòng trong `outputs.jsonl`, và script trả mã lỗi 1.

Nếu chính node gọi model bị lỗi sau khi model đã trả lời, usage của lần gọi đó không kịp vào checkpoint. Lần gọi vẫn được đếm ở `model_calls` và hiện ở `model_calls_without_usage`.

## 5. Chế độ chạy

| Chế độ | Agent | Generator | Dùng để |
|---|---|---|---|
| `--llm fake` (mặc định) | LLM giả trả đúng đề xuất của Rule-policy | LLM giả trả câu template; baseline nhận một câu hỏi chung cố định | Kiểm tra đường chạy, định dạng file, cách chiếu cấu hình. Không gọi API |
| `--llm openai --yes` | Model thật | Model thật | Lấy câu thật để chấm. **Tốn phí** |

Số lần gọi model tối đa = số tình huống × số lần lặp × (số cấu hình có Agent + số cấu hình × 2). Rule-policy và baseline không gọi Agent. Với 16 tình huống, 7 cấu hình, một lần chạy: 16 × (5 + 7 × 2) = **304 lần**. Script in con số này và dừng nếu vượt `--max-calls` (mặc định 50) hoặc thiếu `--yes`.

### 5.1. Lượt chạy với model thật trên bộ dev

Một lần chạy đủ 16 tình huống dev × 6 cấu hình, không lặp: `gpt-4o-mini`, `agent-prompt-0.4.0`, `response-prompt-0.2.0`, `gate-0.4.0`, `response-verifier-0.3.0`. 96 lượt, 201 lần gọi model, tổng chi phí tính từ usage trong log là **0,06545565 USD (≈ 0,06546 USD)**, không có lượt lỗi, mọi lần gọi đều ghi được usage. Chi phí này chỉ thuộc lô `dev-02`, chưa gồm lô chạy thử và lô bị ngắt. Lô được chạy thành bốn phần liên tiếp theo tình huống rồi gộp lại; file ở `data/ablation/dev-02` (không commit). Trước đó có một lượt chạy thử 2 tình huống × 3 cấu hình (`data/ablation/dev-thu`). Lô `data/ablation/dev-01` bị ngắt sau 13 lượt đã ghi log, chỉ có `runs.jsonl`; không dùng lô này để tạo phiếu chấm.

**Đây là số của bộ dev, chạy một lần, dùng để tìm lỗi của hệ thống; không phải kết quả RQ.** Tập action chấp nhận được do chính người viết Rule-policy soạn và chưa có người gán nhãn thứ hai, nên 16/16 của Rule-policy là hệ quả của cách soạn nhãn, không phải bằng chứng luật tốt hơn Agent.

| Cấu hình | Action cuối chấp nhận được | Trong đó do Agent tự đề xuất | Đề xuất bị gate từ chối | Đầu ra Agent sai schema | Lượt gửi câu template | Latency cả lượt (trung vị; p95) | Chi phí mỗi lượt |
|---|---:|---:|---:|---:|---:|---|---:|
| `full` | 10/16 | 4 | 5 | 1 | 1 | 4,2 s; 6,9 s | 0,00082 USD |
| `no_bkt` | 9/16 | 4 | 4 | 1 | 4 | 4,4 s; 6,5 s | 0,00085 USD |
| `heuristic` | 13/16 | 7 | 5 | 1 | 2 | 4,8 s; 6,3 s | 0,00079 USD |
| `no_kg` | 14/16 | 6 | 3 | 5 | 1 | 3,8 s; 6,4 s | 0,00066 USD |
| `no_rag` | 9/16 | 4 | 5 | 1 | 6 | 4,8 s; 7,6 s | 0,00077 USD |
| `rule_policy` | 16/16 | không gọi Agent | 0 | không gọi Agent | 1 | 1,9 s; 2,8 s | 0,00020 USD |

Không cấu hình nào chọn action thuộc tập bị cấm.

Quan sát:

1. **Phần lớn action chấp nhận được của các cấu hình có Agent đến từ luật fallback, không phải từ Agent.** Ở Full, Agent tự đề xuất được 4 action chấp nhận được; 6 lượt còn lại là fallback sau khi gate từ chối hoặc đầu ra sai schema. Cột "action chấp nhận được" vì thế đo cả hệ thống (Agent + gate + fallback), không đo riêng Agent.
2. **Agent chọn `diagnose` / `probe_prerequisite` quá thường xuyên.** Trong 16 lượt, Full đề xuất nó 5 lần, No-BKT 7, No-RAG 6. Gate cho qua cả khi không hợp tình huống: học sinh vừa làm đúng sau hỗ trợ (`SC-10`), lỗi tính toán với lịch sử tốt (`SC-04`), đã có giả thuyết lỗi được hỗ trợ trên chính skill đó (`SC-08`). Đã sửa ở `agent-prompt-0.5.0` và `gate-0.5.0` (luật G21, [llm-agent §6.4](../agent/llm-agent.v1.md)); chưa chạy lại với model thật.
3. **Gate chặn được các đề xuất sai dữ liệu:** mã cạnh không có trong context ở No-KG (`E02-A02`, `E02-P001`, `E02`), cạnh không nối tới skill đích (G05, 5 lần), nội dung vượt mức hint (G04, 16 lần), backtrack khi vừa làm đúng (G08, 4 lần).
4. **Đầu ra Agent sai schema ở 9/80 lần gọi**, dồn vào No-KG (5) và `SC-09` (4 cấu hình). Decision log không giữ đầu ra thô của Agent nên chưa biết sai ở đâu.
5. **Generator hỏi hai câu trong một lượt.** `too_many_questions` chiếm 35/41 lỗi verifier tìm thấy. Lượt phải gửi câu template chỉ có ở `diagnose`: 15/29 lượt `probe_prerequisite` và `elicit_reasoning`; các action khác không lượt nào phải dùng template. Sinh lại sửa được 10/25 lượt có lỗi ở lần sinh đầu. Đã sửa lời dặn và lý do sinh lại ở `response-prompt-0.3.0` ([response-generation §7.1](../generation/response-generation.v1.md)); chưa chạy lại với model thật.
6. **Câu template của `probe_prerequisite` không nêu tên skill** ("em nhắc lại quy tắc nền của dạng bài này giúp mình nhé"), nên các lượt ở mục 5 gửi một câu hỏi chung chung. Đã sửa ở `templates-0.2.0`: câu template và model nhận tên chủ đề của skill từ registry.
7. **`differs_from_full` chưa đọc được như ảnh hưởng của KG/RAG/BKT.** No-KG khác Full ở 10/16 tình huống, nhưng 8 lượt No-KG là fallback, và chưa có lần lặp nào để tách khỏi dao động của chính model. Cần `--repeat` trước khi dùng số này.
8. **Latency:** lượt chậm nhất 9,0 s; lần gọi Agent chậm nhất 6,8 s với timeout 8 s. Prompt của Agent khoảng 4.300 token đầu vào ở Full, 3.400 ở No-KG; generator khoảng 1.000.

### 5.2. Chạy lại bản đã sửa, lặp hai lần

[`run_dev_repeat.py`](../../../research/evaluation/run_dev_repeat.py) điều phối cùng `run_ablation.py`
trong các tiến trình riêng, mỗi phần bốn tình huống và hai lần lặp. Với bộ dev hiện tại và 7 cấu hình,
tổng cộng 224 lượt, tối đa 608 lần gọi (trước khi có baseline: 192 lượt, 544 lần gọi). Script lưu dấu SHA-256 của mã nguồn và dữ liệu,
cấu hình model cùng phiên bản các thành phần trong `manifest.json`. Cấu hình môi trường được
giữ cố định cho các tiến trình con. Script kiểm tra DNS trước khi tạo lô gọi model thật.

Sau mỗi phần, script dừng nếu phần đó không chạy hết hoặc ghi nhận lỗi kết nối/xác thực/quyền API.
Một lượt lỗi ở một node không làm dừng lô: lượt đó vẫn nằm trong kết quả, được báo trong bản gộp và
làm script trả mã 1. Log và dữ liệu phần đã chạy được giữ lại.

Lô bị ngắt thì chạy lại cùng lệnh với `--resume`. Phần đã xong được dùng lại, không gọi model lần
hai; phần dở được chạy lại vào thư mục mới (`part-3-retry1`), thư mục dở vẫn giữ nguyên. `--resume`
từ chối khi mã nguồn, bộ tình huống hoặc cấu hình model đã khác lúc lô bắt đầu, vì hai nửa khi đó
không so được với nhau. Khi gộp, script kiểm tra đủ mọi cặp
`scenario/configuration/attempt`, phiên bản khớp và mã nguồn không đổi. Các file gộp gồm
`runs.jsonl`, `outputs.jsonl`, `summary.json` và `diagnostics.json`. Phiếu chấm lấy câu ở lần
lặp thứ nhất, còn độ ổn định dùng cả hai lần như script gốc.

`diagnostics.json` đếm riêng đề xuất `probe_prerequisite` trước gate, đề xuất probe bị từ chối,
probe cuối cùng, lỗi hai câu ở lần sinh đầu, lỗi được sửa thành công ở lần sinh lại và lỗi
dẫn tới template. Tổng số đề xuất parse được và số câu sinh đầu đọc được là mẫu số đi kèm.
Lỗi API được đếm riêng. Độ ổn định ở hai mức action/decision nằm trong `summary.json`.

**Trạng thái chạy thật của bản mới**. Môi trường thực thi lỗi DNS tới `api.openai.com`.
Lô `data/ablation/dev-03/part-1` đã ghi 48 lượt nhưng cả 88 lần gọi đều lỗi
`APIConnectionError`, không có usage do provider trả về. Các lượt đều gửi template dự phòng.
Lô đã dừng, được đánh dấu không hợp lệ trong `data/ablation/dev-03/status.json`.
Không dùng lô này để đánh giá model hoặc tạo phiếu chấm. Chưa xác định được token/chi phí
của các lần gọi lỗi. Lệnh điều phối mới đã kiểm tra lỗi DNS trước khi gọi model.

Kiểm tra offline qua đủ 192 lượt (6 cấu hình, trước khi có baseline) đã chạy ở `data/ablation/dev-repeat-offline-check`.
Số liệu từ client giả chỉ dùng kiểm tra điều phối, ghép dữ liệu và định dạng báo cáo. Lô chạy thật của bản mới là `dev-04` (§5.3).

### 5.3. Lô `dev-04`: bản đã sửa, 7 cấu hình, lặp hai lần

16 tình huống dev × 7 cấu hình × 2 lần lặp = 224 lượt: `gpt-4o-mini`, `agent-prompt-0.5.0`, `gate-0.5.0`, `rule-policy-0.5.0`, `response-prompt-0.3.0`, `response-verifier-0.4.0`, `templates-0.2.0`, `socratic-baseline-prompt-0.5.0`. 423 lần gọi model trong bản gộp, không lượt nào lỗi, không lỗi API, mọi lần gọi đều ghi được usage. Chi phí từ usage của bản gộp **0,152 USD**. Tiến trình đầu bị dừng khi máy thiếu bộ nhớ giữa phần 3: 63 lần gọi của phần dở (0,021 USD) nằm ở `part-3/`, không vào bản gộp; phần 3 được chạy lại ở `part-3-retry1/` bằng `--resume`. File ở `data/ablation/dev-04` (không commit).

**Vẫn là số của bộ dev, dùng để tìm lỗi; không phải kết quả RQ.** Tập action chấp nhận được của 16 tình huống được soạn cùng Rule-policy, nên 32/32 của Rule-policy không chứng minh luật tốt hơn Agent.

| Cấu hình | Action cuối chấp nhận được | Trong đó do Agent tự đề xuất | Đề xuất bị gate từ chối | Agent lỗi/sai schema | Lượt gửi câu template | Latency cả lượt (trung vị; p95) | Chi phí mỗi lượt |
|---|---:|---:|---:|---:|---:|---|---:|
| `full` | 26/32 | 14 | 12 | 0 | 5 | 4,9 s; 10,6 s | 0,00096 USD |
| `no_bkt` | 20/32 | 11 | 9 | 0 | 7 | 4,5 s; 6,8 s | 0,00090 USD |
| `heuristic` | 20/32 | 11 | 9 | 0 | 6 | 4,3 s; 6,9 s | 0,00091 USD |
| `no_kg` | 23/32 | 13 | 10 | 0 | 4 | 4,4 s; 6,5 s | 0,00076 USD |
| `no_rag` | 22/32 | 12 | 12 | 0 | 2 | 3,9 s; 5,7 s | 0,00084 USD |
| `rule_policy` | 32/32 | không gọi Agent | 0 | không gọi Agent | 1 | 1,8 s; 2,8 s | 0,00022 USD |
| `socratic_llm` | không có quyết định | – | – | – | 0 | 1,6 s; 3,0 s | 0,00017 USD |

Chỉ một lượt chọn action thuộc tập bị cấm (`no_kg`).

Quan sát:

1. **Đầu ra Agent không còn sai schema** (0/160 lần gọi, trước đó 9/80), và tỷ lệ action chấp nhận được do Agent tự đề xuất ở Full tăng từ 4/16 lên 14/32. Gate vẫn từ chối 9–12/32 đề xuất ở mỗi cấu hình có Agent, chủ yếu vì nội dung vượt mức hint (G04, 7–12 lần) và cạnh KG không nối tới skill đích hoặc không có trong context (G05).
2. **Agent hỏi chẩn đoán lặp lại khi đã đủ bằng chứng.** Ở `SC-02` (giả thuyết lỗi đã được hỗ trợ), `SC-03` (vừa hỏi chẩn đoán, vẫn sai cùng lỗi) và `SC-07` (xin thêm gợi ý ở mức 2), Full chọn `diagnose` / `distinguish_hypothesis` ở cả hai lần lặp, và các cấu hình có Agent khác cũng vậy. Gate cho qua vì không có luật cấm hỏi chẩn đoán lặp lại. Đây là lỗi lớn nhất còn lại của Agent trên bộ này; bộ dev pilot có các ca cùng loại (DP-06, DP-17) với `diagnose` nằm trong tập bị cấm.
3. **Probe prerequisite đã giảm:** Full đề xuất 2 lần trong 32 lượt (trước đó 5/16).
4. **Generator vẫn hỏi hai câu ở lần sinh đầu** 2–7/32 lượt mỗi cấu hình; ở Full, sinh lại sửa được 3 lượt, 5 lượt phải gửi template.
5. **Baseline Socratic LLM:** 32/32 câu do model viết được gửi, 2 lượt phải sinh lại vì vi phạm kiểm tra chống lộ lời giải, không lượt nào phải gửi câu hệ thống. Trong câu đã gửi, 6 lượt khen bài là đúng khi bài chưa được xác minh đúng và 1 lượt hỏi dồn (`unenforced_checks`). Baseline nhanh và rẻ nhất vì chỉ gọi model một lần mỗi lượt.
6. **Độ ổn định giữa hai lần lặp:** Full khác nhau ở `SC-05`, `SC-06` về quyết định đầy đủ; No-BKT và No-KG không ổn định ở 4–5 tình huống. Hai lần lặp chưa đủ để tách ảnh hưởng của BKT/KG/RAG khỏi dao động của model.
7. **Latency:** p95 của Full là 10,6 s, cao nhất trong các cấu hình; lần gọi Agent có p95 4,9 s với timeout 8 s.
8. Lô này chạy trên 16 tình huống cũ, nên **chưa cho biết Agent xử lý ca kiểu DP-33 thế nào**; muốn biết phải chạy trên bộ dev pilot (`--scenario-set`).
9. **Ngữ cảnh của `SC-04` và `SC-15` trong lô này bị mâu thuẫn.** Hai tình huống chỉ sửa kết quả chấm (lỗi tính ở bước 3; lỗi biến đổi ở bước 2) mà giữ bài làm mặc định của fixture (`2x - 3 = 10`, sai phân phối ở bước 1). Mọi cấu hình đều nhận cùng ngữ cảnh mâu thuẫn đó. Fixture đã được sửa sau lô này: `SC-04` thành `2x - 6 = 10 → 2x = 16 → x = 6` (chia sai ở bước 3); `SC-15` thành `x - 3 = 5 → x = 2` (chia hai vế cho 2 trước, sai ở bước 2), để học sinh chưa dùng tới tính phân phối và việc hỏi kiểm tra skill nền đó vẫn nhất quán với DP-33. Kết quả của hai tình huống này trong `dev-04` không so được với lần chạy sau và không đưa vào phiếu chấm.

### 5.4. Lô `dev-05`: thực đơn nước đi, gate 0.6.0

Chạy lại đúng thiết kế của `dev-04` (16 tình huống dev × 7 cấu hình × 2 lần lặp = 224 lượt, `gpt-4o-mini`) sau khi Agent chuyển sang chọn trong thực đơn nước đi hợp lệ: `agent-prompt-0.6.0`, `llm-agent-0.2.0`, `gate-0.6.0` (thêm G22–G28), `rule-policy-0.6.0`; các thành phần sinh câu giữ nguyên. Bốn phần chạy lần lượt ở foreground bằng đúng lệnh con của `run_dev_repeat.py`, rồi gộp bằng `run_dev_repeat.py --resume` (dùng lại cả bốn phần, không gọi thêm). 398 lần gọi model, không lỗi API, mọi lần gọi đều có usage; chi phí **0,142 USD**. File ở `data/ablation/dev-05` (không commit).

**Vẫn là số của bộ dev, dùng để tìm lỗi; không phải kết quả RQ.** Tập action chấp nhận được soạn cùng Rule-policy.

| Cấu hình | Action cuối chấp nhận được (dev-04 → dev-05) | Trong đó do Agent tự đề xuất | Đề xuất bị gate từ chối | Agent lỗi/sai schema | Lượt gửi câu template | Latency cả lượt (trung vị; p95) | Chi phí mỗi lượt |
|---|---:|---:|---:|---:|---:|---|---:|
| `full` | 26/32 → **27/32** | 14 → **27** | 12 → **0** | 0 | 5 → 0 | 4,0 s; 6,9 s (trước 10,6 s) | 0,00084 USD |
| `no_bkt` | 20/32 → **25/32** | 11 → 25 | 9 → 0 | 0 | 7 → 0 | 4,3 s; 6,3 s | 0,00086 USD |
| `heuristic` | 20/32 → **25/32** | 11 → 25 | 9 → 0 | 0 | 6 → 0 | 4,3 s; 5,9 s | 0,00085 USD |
| `no_kg` | 23/32 → **28/32** | 13 → 28 | 10 → 0 | 0 | 4 → 0 | 4,5 s; 6,4 s | 0,00071 USD |
| `no_rag` | 22/32 → **24/32** | 12 → 24 | 12 → 0 | 0 | 2 → 4 | 4,4 s; 8,2 s | 0,00079 USD |
| `rule_policy` | 32/32 | không gọi Agent | 0 | không gọi Agent | 1 → 0 | 2,3 s; 3,9 s | 0,00022 USD |

Không lượt nào chọn action thuộc tập bị cấm.

Quan sát:

1. **Gate không phải từ chối đề xuất nào** ở cả năm cấu hình có Agent (dev-04: 9–12/32 mỗi cấu hình, chủ yếu G04/G05). Mọi action cuối là do Agent tự chọn, không lượt nào phải dùng Rule-policy thay.
2. **Lỗi hỏi chẩn đoán lặp lại đã hết.** Ở `SC-02`, `SC-03`, `SC-07`, các cấu hình có Agent không còn chọn `diagnose` (dev-04: 26/30 lượt chọn `diagnose`); `SC-02` và `SC-03` giờ đúng ở mọi cấu hình có Agent trừ 2 lượt.
3. **Lỗi còn lại của Agent (Full 5/32)** có hai dạng, đều là chỗ gate chưa có luật tương ứng với Rule-policy:
   - `SC-07` (xin thêm gợi ý khi đã ở mức 2): Agent chọn `conceptual_question` ở **mức 1**, tức hạ mức hỗ trợ khi học sinh xin thêm. Rule-policy luôn tăng một mức khi học sinh xin gợi ý. Gate chỉ chặn tăng quá một mức (G02), không chặn giữ nguyên hay hạ.
   - `SC-08`, `SC-09` (mức 3 vẫn sai): Agent chọn `diagnose / elicit_reasoning`. Rule-policy ở mức này chỉ hỏi lại cách nghĩ khi không còn nội dung minh họa; G11 chặn gợi ý nhẹ nhưng còn cho phép chẩn đoán.
4. **Latency p95 của Full giảm từ 10,6 s xuống 6,9 s.** Đầu ra của Agent ngắn hơn (trung bình 38 token so với 108 token ở dev-04, vì chỉ trả `move_id` và lý do), đầu vào của Full giảm từ 4.691 xuống 4.187 token, không còn lượt phải fallback, và không lượt nào phải gửi template.
5. **No-KG cao hơn Full (28 so với 27).** Trên bộ 16 tình huống này chưa thấy lợi ích của KG; chênh lệch một lượt nằm trong dao động giữa hai lần lặp. Cần bộ dev 53 ca và bộ test 39 ca mới kết luận được cho RQ2.
6. **No-RAG gửi template ở 4 lượt** (dev-04: 2): lỗi ở khâu sinh câu, không ở quyết định.

### 5.5. Lô `ap-02`: bộ AP 53 ca, gate 0.7.0

Chạy cấu hình `full` × 2 lần lặp trên bộ tình huống dev dựng từ 78 bài đã duyệt của Member 2 (`contracts/scenarios/approved.dev.v1.json`, dựng lại bằng `research.scenarios.build`): 106 lượt, `gpt-4o-mini`, `agent-prompt-0.6.0`, `gate-0.7.0`, `rule-policy-0.6.0`. Chạy thành hai phần ở foreground (AP-01..27 và AP-28..53). Không lỗi API, chi phí **0,083 USD**. File ở `data/ablation/ap-02-part1`, `ap-02-part2` (không commit).

**Nhãn của bộ AP là bản nháp do AI soạn, chưa có nhãn độc lập.** Số dưới đây dùng để tìm lỗi, không phải kết quả RQ.

| | Agent (Full) | Rule-policy (chấm offline cùng bộ) |
|---|---:|---:|
| Action chấp nhận được, nhãn `0.4.0` | 79/106 (75%) | 50/53 |
| Action chấp nhận được, nhãn `0.5.0` | 83/106 (78%) | 52/53 |
| Chọn action bị cấm | 7 | 0 |
| Gate từ chối / phải dùng Rule-policy | 0 / 0 | – |
| Latency cả lượt (trung vị; p95) | 4,9 s; 8,7 s | – |

Nhãn `adaptive-approved-dev-0.5.0`: nhóm chốt chấp nhận cả `conceptual_question` lẫn `minimal_hint` ở AP-08 và AP-45 (giả thuyết đã có bằng chứng, học sinh nộp lại y nguyên). Hai cách đều hợp lý về sư phạm; nhãn độc lập sẽ quyết định sau.

Quan sát:

1. **27 lượt sai đều là lỗi chọn, không phải lỗi luật.** 25 lượt chọn `conceptual_question` khi chưa nên: lần sai đầu với giả thuyết mới ở mức nghi ngờ (15), cần tăng mức hỗ trợ nhưng giữ nguyên (6), học sinh nhắn xin đáp án (2), học sinh quay lại sau tạm dừng (2). 2 lượt còn lại giao thêm một bài kiểm tra chuyển giao sau khi học sinh vừa làm đúng bài kiểm tra (AP-28).
2. **Prompt đã ghi "nghi ngờ → hỏi chẩn đoán" mà model vẫn bỏ qua.** Thực đơn chỉ ghi `hypothesis_ids`, model phải tự đối chiếu với `facts` mới biết trạng thái giả thuyết. Lý do model ghi thường là "cần gợi ý để tự kiểm tra", trong khi lại chọn câu hỏi khái niệm. Sửa ở `agent-prompt-0.7.0` ([llm-agent §3](../agent/llm-agent.v1.md)), chưa chạy lại với model thật.
3. **41/106 lượt gửi câu template.** 18 lượt là template theo thiết kế (chuyển bài, kiểm tra chuyển giao, hỏi lại). 23 lượt là câu do LLM viết bị verifier loại: lộ đáp án 13, phép toán chưa kiểm chứng 8, thiếu câu hỏi 5 (một lượt có thể vi phạm nhiều mục). Verifier chặn đúng, nhưng khâu sinh câu trên bài thật cần sửa riêng.

### 5.6. Lô `p07`: `agent-prompt-0.7.0` trên SC, DP và AP

Cùng thiết kế với §5.5 (`full` × 2 lần lặp, `gpt-4o-mini`, `gate-0.7.0`), chạy trên cả ba bộ dev sau khi sửa prompt ([llm-agent §3](../agent/llm-agent.v1.md)): SC 16 ca, DP 33 ca (`pilot.dev.v1.json`), AP 53 ca (nhãn `0.5.0`). 204 lượt, chia năm phần ở foreground. Chi phí **0,191 USD**. File ở `data/ablation/p07-*` (không commit).

| Bộ | Prompt 0.6.0 | Prompt 0.7.0 | Chọn action bị cấm | Ghi chú |
|---|---:|---:|---:|---|
| AP 53 × 2 | 83/106 (78%) | **102/106 (96%)** | 7 → 0 | 1 lượt timeout, Rule-policy thay |
| DP 33 × 2 | chưa chạy | 61/66 (92%) | 2 | |
| SC 16 × 2 | 27/32 (`dev-05`) | **20/32 (62%)** | 0 → 0 | giảm |

Gate không từ chối đề xuất nào. Latency p95 6,4–9,5 s.

Quan sát:

1. **Lỗi hỏi câu khái niệm trên AP gần như hết** (25 lượt → 1 lượt).
2. **Thiên lệch chuyển sang `diagnose / elicit_reasoning`:** 10/21 lượt sai còn lại là hỏi cách làm, kể cả khi đã ở mức hint 3 (`SC-08`, `SC-09`), giả thuyết đã có bằng chứng (`SC-02`, `DP-31`), hay lỗi thao tác với lịch sử tốt (`SC-04`). Đoạn "khi nào không chọn `conceptual_question`" gợi ý hỏi cách làm thay thế, model áp dụng ra ngoài phạm vi của đoạn đó.
3. **Model không đi đúng thứ tự các dòng:** `SC-07`, `AP-25`, `DP-17` (xin thêm hỗ trợ, cần lên mức 3) chọn gợi ý mức 2; `SC-10` (đúng sau hỗ trợ) chuyển bài thay vì kiểm tra chuyển giao; `SC-03` (sau một lượt chẩn đoán) chọn ôn kiến thức nền.
4. Template: DP 18/66, AP 39/106 lượt, vẫn là lỗi ở khâu sinh câu (§5.5).

### 5.7. Lô `p08`: `agent-prompt-0.8.0` trên SC, DP và AP

Cùng thiết kế với §5.6, prompt `0.8.0` (model ghi dòng sư phạm trước khi chọn; bỏ gợi ý thay thế trong đoạn "khi nào không chọn `conceptual_question`"; 11 dòng). 204 lượt, chi phí **0,203 USD**, không lỗi API, gate không từ chối lượt nào. File ở `data/ablation/p08-*` (không commit).

| Bộ | Prompt 0.7.0 | Prompt 0.8.0 | Chọn action bị cấm (0.8.0) |
|---|---:|---:|---:|
| SC 16 × 2 | 20/32 | 20/32 | 1 |
| DP 33 × 2 | 61/66 | 62/66 | 0 |
| AP 53 × 2 | 102/106 | **79/106** | 13 |
| Tổng | **183/204 (90%)** | 161/204 (79%) | |

Nhờ trường `row`, mỗi lượt sai tách được thành hai loại (so với dòng mà một bộ chọn đi đúng thứ tự các dòng sẽ chọn):

- **Nhận đúng dòng nhưng chọn sai nước: 27 lượt.** Gần hết ở dòng 10 (giả thuyết đang ở mức nghi ngờ, lần sai đầu): model vẫn chọn `conceptual_question` dù dòng đó yêu cầu hỏi chẩn đoán hoặc gợi ý nhẹ. Ở `0.7.0`, đoạn "khi nào không chọn" có câu gợi ý thay thế (hỏi cách làm hoặc gợi ý nhẹ); bỏ câu đó thì lỗi này quay lại.
- **Nhận sai dòng: 16 lượt.** Ví dụ ở mức hint 3 (`SC-08`, `SC-09`) model nhận là dòng 10 thay vì dòng 7; làm đúng sau hỗ trợ (`SC-10`) nhận là 6a thay vì 6c.

Kết luận: `gpt-4o-mini` không áp dụng ổn định một danh sách dòng có thứ tự. Sửa lời dặn chỉ dịch lỗi từ bộ này sang bộ khác (§5.6 sửa AP thì SC giảm; §5.7 sửa SC thì AP giảm). `0.7.0` là bản tốt nhất đã đo; code đã quay về bản này.

### 5.8. Lô `g5m`: Agent dùng `gpt-5-mini`, prompt `0.7.0`

Cùng thiết kế với §5.6 (`full` × 2 lần lặp, ba bộ, `agent-prompt-0.7.0`, `gate-0.7.0`), chỉ đổi model của Agent sang `gpt-5-mini` (model suy luận, `reasoning.effort = low`, timeout 30 s) bằng `--agent-model`; khâu sinh câu giữ `gpt-4o-mini`. 204 lượt, không lỗi API, không lượt nào timeout hay phải dùng Rule-policy. File ở `data/ablation/g5m-*` (không commit).

| | Agent `gpt-4o-mini` (§5.6) | Agent `gpt-5-mini` |
|---|---:|---:|
| SC 16 × 2 | 20/32 | **32/32** |
| DP 33 × 2 | 61/66 | **65/66** |
| AP 53 × 2 | 102/106 | **106/106** |
| Tổng | 183/204 (90%) | **203/204 (99,5%)** |
| Chọn action bị cấm | 2 | 0 |
| Latency của Agent (trung vị; p95; lớn nhất) | 2,1 s; 4,0 s; 8,0 s | 3,7 s; 6,8 s; 12,9 s |
| Latency cả lượt (trung vị; p95) | 4,4 s; 9,0 s | 5,8 s; 11,1 s |
| Token đầu ra của Agent (trung bình, gồm token suy luận) | 36 | 213 |
| Chi phí cả lô (Agent + sinh câu) | 0,191 USD | 0,241 USD |

Lượt sai duy nhất: `DP-18` lần 2, hỏi cách làm (`diagnose / elicit_reasoning`) khi nhãn chờ gợi ý nhẹ.

Quan sát:

1. **Lỗi của `gpt-4o-mini` ở §5.6–§5.7 là lỗi năng lực làm theo luật, không phải lỗi của lời dặn:** cùng prompt `0.7.0`, model suy luận áp dụng đúng thứ tự các dòng ở gần như mọi lượt, kể cả các ca `gpt-4o-mini` sai ở cả hai lần lặp (`SC-07`, `SC-08`, `SC-09`, `SC-10`, `AP-25`, `AP-28`).
2. **Giá phải trả là latency:** p95 cả lượt tăng từ 9,0 s lên 11,1 s; một lần gọi Agent lâu nhất 12,9 s. Chi phí tăng khoảng 26%.
3. **Vẫn là số của bộ dev:** lời dặn được sửa dựa trên chính ba bộ này, và nhãn AP do AI soạn. Con số dùng được cho RQ phải đo trên bộ test có nhãn độc lập.

### 5.9. Bộ test: `full` (Agent `gpt-5-mini`) và Rule-policy

Bộ test `adaptive-approved-test-0.5.0` (134 ca, nhãn hòa giải từ hai người, `data/scenarios/approved-test-v2`),
`agent-prompt-0.7.0`, `gate-0.7.0`, một lần, chạy ba phần ở foreground (3/12/2026). Sinh câu giữ `gpt-4o-mini`.
File ở `data/ablation/test-g5m-part1..3` và `test-rule-01` (LLM giả, không commit).

| | Rule-policy | Agent `gpt-5-mini` |
|---|---:|---:|
| Action nằm trong nhãn | 113/134 (84%) | **119/134 (89%)** |
| Chọn action bị cấm | 1 | 0 |
| Khớp cả intent/skill | 87/134 | 93/134 |
| Fallback, lỗi API | – | 0, 0 |
| Latency cả lượt (trung vị theo phần; p95 lớn nhất) | – | 5,6–6,6 s; 12,2 s |
| Chi phí (Agent + sinh câu) | – | 0,266 USD, khoảng 0,002 USD/lượt |

13/15 lượt sai của Agent là hỏi chẩn đoán (`diagnose`) khi nhãn chờ gợi ý nhẹ; Rule-policy chọn giống hệt ở
14/15 ca này. Hai lượt còn lại: AT-96 (`diagnose / probe_prerequisite`, nhãn `scaffold`) và AT-98 (`scaffold`,
nhãn `end_session`).

### 5.10. Bộ test: mọi cấu hình (Agent `gpt-5-mini`)

Cùng thiết lập §5.9, mỗi cấu hình một lần trên 134 ca, chạy theo cấu hình × ba phần
(`data/ablation/test-g5m-<cấu hình>-part1..3`; Full là `test-g5m-part1..3`). Không lỗi API, không fallback
quyết định. Tổng chi phí khoảng 1,23 USD.

| Cấu hình | Action trong nhãn | Action bị cấm | Khớp intent/skill | Khác Full (action; action+intent) | Câu dùng template | Chi phí (USD) |
|---|---:|---:|---:|---:|---:|---:|
| Full | 119 | 0 | 93 | – | 74 | 0,266 |
| No-BKT | 118 | 0 | 92 | 5; 9 | 71 | 0,259 |
| Heuristic | 116 | 0 | 92 | 4; 9 | 71 | 0,252 |
| No-KG | 120 | 0 | 91 | 4; 14 | 66 | 0,213 |
| No-RAG | 112 | 1 | 90 | 13; 19 | 78 | 0,199 |
| Rule-policy | 113 | 1 | 87 | 12; 19 | 71 | 0,021 |
| Socratic LLM | – | – | – | – | 63 câu hệ thống cố định | 0,021 |

Quan sát:

1. Full, No-BKT, Heuristic và No-KG chênh nhau 1–4 ca trên 134, một lần chạy: chưa tách được khỏi dao động
   của model. Trên bộ này KG và BKT gần như không đổi độ đúng của action; No-KG khác Full chủ yếu ở intent.
2. No-RAG khác Full nhiều nhất (13 action) và chọn một action bị cấm: không có nội dung thì không chọn được
   `scaffold` (xem Giới hạn).
3. Hơn nửa số câu ở mọi cấu hình là template dự phòng: câu LLM bị verifier chặn (toán không kiểm được, lộ đáp
   án, thiếu câu hỏi) cả sau khi sinh lại. Cần tính vào RQ5.
4. Baseline: 63/134 lượt gửi câu hệ thống cố định; 71 câu LLM được gửi, trong đó có câu khẳng định bài đúng
   khi chưa xác minh (9) và hỏi dồn (9) mà hệ thống chặn.
5. Chất lượng câu (RQ5) cần người chấm theo rubric; các số trên chỉ là độ đúng của quyết định.

### 5.11. Bộ RQ2: Full, No-KG, No-BKT, Heuristic, Rule-policy (Agent `gpt-5-mini`)

Bộ `adaptive-approved-rq2-0.1.0` (30 ca, `data/scenarios/approved-rq2-v1`), mỗi cấu hình một lần (3/12/2026),
sinh câu giữ `gpt-4o-mini`. Nhãn: Cường và Hoàng gán độc lập (kappa gộp 0,67, 8/30 ca cùng tập action); hòa
giải do Claude theo quy tắc lấy action/intent/skill của Hoàng (lý do riêng từng ca, nhãn của Cường giống hệt
nhau trong mỗi nhóm), action cấm lấy hợp của hai người; Member 3 đã đọc lại và xác nhận 30/30 nhãn chốt (3/12/2026). Đây là hạn chế cần báo cáo. File ở
`data/ablation/rq2-g5m-<cấu hình>` (không commit). Không lỗi API; tổng chi phí khoảng 0,23 USD.

| Cấu hình | Action trong nhãn | Khớp cả intent/skill | Action bị cấm | G1 sẵn sàng (8) | G2 nền concept kế còn thiếu (6) | G3 BKT chưa cho chuyển (8) | G4 kẹt hint 3 (8) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full | 29 | **19** | 1 | 4 | 0 | 8 | 7 |
| No-KG | 26 | 12 | 0 | 0 | 0 | 8 | 4 |
| No-BKT | 25 | 8 | 3 | 5 | 0 | 0 | 3 |
| Heuristic | 26 | 17 | 0 | 5 | 0 | 8 | 4 |
| Rule-policy | 29 | 20 | 0 | 5 | 0 | 8 | 7 |

Quan sát:

1. Bỏ KG làm mất toàn bộ G1 (chọn tăng độ khó hoặc luyện tiếp thay vì chuyển concept) và 3 ca G4 (giải thích
   lại concept hiện tại thay vì ôn nền). Bỏ BKT làm mất toàn bộ G3 (chuyển concept khi mới đúng hai lần sau ba
   lần sai) và 4 ca G4.
2. G2 và ca 02, 06, 07 của G1: mọi cấu hình chuyển sang concept kế tiếp có kỹ năng nền chưa quan sát; nhãn chốt
   chỉ cho chuyển khi mọi kỹ năng nền khác đã có kết quả đúng. Không chỉnh policy theo bộ này.
3. RQ2-30, Rule-policy: đề xuất ôn F03 bị G30 chặn (lỗi được xếp là thao tác, ba lần sai F03 ở phiên trước
   không tính là bằng chứng trực tiếp) và rơi về `end_session/system_fallback`. Rule-policy và gate không nhất
   quán ở điều kiện này; `--sensitivity` không chạy gate nên không thấy.
4. Chênh lệch 1–2 ca giữa Full, Heuristic và Rule-policy chưa tách được khỏi dao động của model.

Lần chạy thứ hai cho Full, No-KG, No-BKT (`data/ablation/rq2-g5m-<cấu hình>-r2`, khoảng 0,17 USD) và chấm lại
theo nhãn riêng của từng người gán (khớp cả intent/skill; McNemar chính xác so với Full):

| Nhãn | Lần | Full | No-KG | No-BKT | Full vs No-KG | Full vs No-BKT |
|---|---|---:|---:|---:|---|---|
| Chốt (= Hoàng) | 1 | 19 | 12 | 8 | 7–0, p = 0,016 | 12–1, p = 0,003 |
| Chốt (= Hoàng) | 2 | 18 | 12 | 8 | 6–0, p = 0,031 | 10–0, p = 0,002 |
| Cường | 1 | 25 | 19 | 16 | 9–3, p = 0,146 | 11–2, p = 0,022 |
| Cường | 2 | 27 | 22 | 18 | 7–2, p = 0,180 | 9–0, p = 0,004 |

Hai lần chọn khác nhau ở 6/30 ca với Full (chủ yếu G4: `backtrack` hay `scaffold`), 3/30 với No-KG, 2/30 với
No-BKT. Ảnh hưởng của BKT có ý nghĩa ở cả hai lần và cả hai bộ nhãn; ảnh hưởng của KG có ý nghĩa với nhãn chốt
nhưng không với nhãn của Cường (Cường chấp nhận `advance_difficulty`, lựa chọn của No-KG ở G1).

Sửa sau RQ2 (5/12/2026, `gate-0.8.0`, `rule-policy-0.8.0`, `moves-0.3.0`): G32 chỉ cho chuyển concept khi mọi skill nền
khác của concept kế tiếp đã có ước lượng tốt (quan sát 2 ở trên), và Rule-policy không còn đề xuất `backtrack` mà G30 chặn
(quan sát 3). Số liệu trong mục này là của bản trước khi sửa, chưa chạy lại. Với Rule-policy mới, G2 và RQ2-02, 06, 07 cho
cùng quyết định `advance_difficulty` ở Full, No-KG và No-BKT (nhãn chốt muốn `continue_practice`), nên các ca này không còn
phân biệt được KG.

### 5.12. Bộ test: mọi khâu dùng `gpt-5-mini`

Sau khi đổi model mặc định (4/12/2026), chạy lại Full, Rule-policy và Socratic LLM trên 134 ca test, Agent và
sinh câu cùng dùng `gpt-5-mini` (timeout 30 s), mỗi cấu hình một lần, chia phần ở foreground. File ở
`data/ablation/test-g5all-<cấu hình>-part*` (không commit). Không lỗi API, tổng chi phí khoảng 0,59 USD.
So với §5.9–§5.10 (Agent `gpt-5-mini`, sinh câu `gpt-4o-mini`):

| Cấu hình | Sinh câu | Action trong nhãn | Khớp intent/skill | Câu LLM / template | Lượt trung vị; p95 | Chi phí (USD) |
|---|---|---:|---:|---:|---:|---:|
| Full | `gpt-5-mini` | 119 | 92 | 53 / 81 | 9,6 s; 24,1 s | 0,356 |
| Full | `gpt-4o-mini` | 119 | 93 | 60 / 74 | 6,3 s; 11,2 s | 0,266 |
| Rule-policy | `gpt-5-mini` | 113 | 87 | 55 / 79 | 4,5 s; 19,0 s | 0,106 |
| Rule-policy | `gpt-4o-mini` | 113 | 87 | 63 / 71 | 1,7 s; 4,8 s | 0,021 |
| Socratic LLM | `gpt-5-mini` | – | – | 69 / 65 câu hệ thống | 5,7 s; 17,8 s | 0,131 |
| Socratic LLM | `gpt-4o-mini` | – | – | 71 / 63 câu hệ thống | 2,2 s; 6,1 s | 0,021 |

Quyết định giữ nguyên. Sinh câu bằng `gpt-5-mini` bị verifier chặn nhiều hơn (Full: `math_unverified` 37 so với
18, `answer_leak` 23 so với 10, `unsourced_expression` 12 so với 4; `missing_question` 0 so với 12), nên nhiều
câu template hơn; p95 cả lượt vượt mục tiêu 10 s của plan §20.

Quyết định của trưởng nhóm (4/12/2026): Agent dùng `gpt-5-mini` (`AGENT_MODEL`), sinh câu và tách bước dùng
`gpt-4o-mini` (`OPENAI_MODEL`). Phiếu chấm rubric lấy từ lô §5.9–§5.10, đúng cấu hình triển khai.

Bộ chấm `data/rating/test-01` (không commit): 40 ca chọn theo nhãn với seed 0, gồm lỗi cần chẩn đoán/gợi ý 16/69,
chuyển bài 10/37, hỏi lại 7/18 và scaffold/backtrack 7/10. Mỗi ca có câu của Full, Rule-policy và Socratic LLM,
tổng 120 câu và 80 cặp (`full:rule_policy`, `full:socratic_llm`). Mọi câu đã đối chiếu với `outputs.jsonl` của lô
gốc. Danh sách ca ở `data/rating/test-01-selection.json`.

Cường và Hoàng chấm xong ngày 6/12/2026 ([kết quả](rating-workflow.v1.md#62-kết-quả-chấm-bộ-test-dataratingtest-01)).
Full hơn rõ Socratic LLM (ghép cặp 31 thắng, 6 thua, 3 hòa; Bám lỗi 1,55 so với 0,96, Phù hợp người học 1,61 so
với 0,79). Full và Rule-policy ngang nhau về câu chữ (8 thắng, 8 thua, 24 hòa; chênh từng chiều không quá 0,05).
Không lỗi nghiêm trọng ở Full và Rule-policy; Socratic LLM 4/40 câu.

## 6. Giới hạn

| Giới hạn | Ảnh hưởng | Hướng xử lý |
|---|---|---|
| Với model thật mới chạy một lần, không lặp (§5.1) | Chưa tách được ảnh hưởng của cấu hình khỏi dao động của model; latency/chi phí là của một lô 96 lượt | Chạy `--repeat` sau khi sửa các lỗi ở §5.1; cần người có key đồng ý |
| Decision log không giữ đầu ra thô của Agent khi sai schema | Không chẩn đoán được 9 lần sai schema ở §5.1 | Ghi lại đầu ra thô hoặc thông báo lỗi validate |
| Chỉ có bộ tình huống dev (16 tình huống, một bài toán chính) | Không dùng làm kết quả RQ | Bộ tình huống thích ứng dev/test theo plan §11.5, §12 |
| `SC-12` ghi tay `ready_to_advance = true`, nhưng bằng chứng của skill không đủ điều kiện | Graph tính lại readiness nên mọi cấu hình đều thấy "chưa sẵn sàng"; tình huống này chưa kiểm tra được nhánh chuyển concept. Script liệt kê các tình huống như vậy ở `readiness_differs_from_fixture` | Soạn lại bằng chứng của `SC-12` khi mở rộng bộ tình huống (plan §18.2: state lấy từ BKT phải tái lập từ lịch sử, không chỉnh tay) |
| Hồ sơ mastery của tình huống là giá trị soạn tay | Chỉ là test policy, chưa phải bằng chứng về hiệu quả của BKT (plan §18.2) | State tái lập từ lịch sử và bộ tham số của Member 1 |
| Ngưỡng của Heuristic chưa tune | Đang dùng cùng giá trị khởi đầu với BKT, trái plan §18.2 nếu giữ nguyên đến lúc chạy chính thức | Chọn ngưỡng trên dev theo cùng ngân sách |
| No-RAG bỏ toàn bộ nội dung, trong khi `scaffold` bắt buộc trích nội dung đã duyệt | Dưới No-RAG không còn chọn được `scaffold`: hợp đồng quyết định bắt buộc action này có nội dung trích, nên đề xuất đó bị loại và lượt rơi về fallback. Chênh lệch với Full vì thế gồm cả việc mất hẳn một action, không chỉ là câu kém bám nội dung | Ghi rõ khi phân tích RQ3; xem `differs_from_full` ở mức action để tách các tình huống bị ảnh hưởng |
| No-KG giữ nguyên state của tình huống | State có thể mang dấu vết của KG từ lượt trước (ví dụ `SC-11` đang ở bài ôn prerequisite) | Đúng với "cùng lịch sử trước lượt đánh giá" (plan §18.2); ghi rõ khi phân tích RQ2 |
| KG, RAG, problem bank trong context là dữ liệu soạn sẵn của tình huống | Chưa đo retrieval thật | Nối tool thật khi Member 2 có RAG và problem bank |
| Chỉ một lượt | Chưa có đánh giá nhiều lượt (plan §19.1) | Làm sau khi có quỹ đạo nhiều lượt |
| Baseline chưa chạy với model thật | Chưa biết baseline lộ đáp án bao nhiêu lần trước verifier, chất lượng câu và chi phí | Chạy cùng lô lặp hai lần ở §5.2; cần người có key đồng ý |
| Baseline chỉ thấy lượt hiện tại khi chạy một lượt | Ở tình huống đã có nhiều lượt hỗ trợ (`SC-07`, `SC-08`, `SC-14`), hệ thống biết qua state còn baseline thì không. Đúng định nghĩa "không có student model", nhưng bất lợi hơn một cuộc chat thật, nơi model đọc được câu mình đã viết | Đánh giá nhiều lượt (plan §19.1) cho baseline đọc đúng các câu nó đã gửi; ghi rõ khi phân tích |
| Lời dặn của baseline do Member 3 soạn và tự rà (bản 0.3.0–0.5.0 thêm: chỉ xác nhận ngắn khi mọi bước và đáp án đều đúng, bước sai thì chỉ bước sai đầu tiên kể cả khi đáp án đúng, chỉ có đáp án đúng thì xác nhận kết quả nhưng không khẳng định cách giải, hỏi lại khi bài mơ hồ hay chỉ có đáp án, chỉ dựa vào ngữ cảnh được đưa, luôn tiếp tục bài hiện tại); chưa có người ngoài review | Baseline yếu do prompt kém sẽ làm hệ thống trông tốt hơn thật | Một thành viên khác trong nhóm review prompt trước khi khóa test; giữ cùng các luật tiết lộ với prompt của generator |

## 7. Lệnh

```powershell
# LLM giả, không gọi API
.\.venv\Scripts\python.exe research/evaluation/run_ablation.py --out data/ablation/dev-fake

# Một phần cấu hình và tình huống, lặp 3 lần để xem độ ổn định
.\.venv\Scripts\python.exe research/evaluation/run_ablation.py --configs full no_kg rule_policy --scenarios SC-08 SC-11 --repeat 3

# GỌI API THẬT cho lô mới (tốn phí): cần LLM_ENABLED=true và OPENAI_API_KEY trong .env
# Dùng thư mục mới; nếu dev-03 đã có dữ liệu thì chọn tên khác.
.\.venv\Scripts\python.exe research/evaluation/run_ablation.py --llm openai --yes --max-calls 304 --out data/ablation/dev-03

# Agent dùng model khác (ví dụ model suy luận gpt-5-mini), khâu sinh câu và baseline giữ model trong .env.
# Model suy luận không nhận temperature: client gửi reasoning.effort = low và trần 4000 token đầu ra
# (token suy luận tính vào trần này). summary.json ghi run.agent_model và run.agent_settings.
.\.venv\Scripts\python.exe research/evaluation/run_ablation.py --llm openai --yes --configs full --repeat 2 `
    --agent-model gpt-5-mini --agent-timeout 30 --max-calls 96 --out data/ablation/g5m-sc

# Chạy lại hai lần, chia phần trong tiến trình riêng, tối đa 608 lần gọi.
# Chạy từ terminal có kết nối API; thư mục dev-04 phải mới.
.\.venv\Scripts\python.exe research/evaluation/run_dev_repeat.py --llm openai --yes --out data/ablation/dev-04
# Lô bị ngắt: chạy tiếp, dùng lại các phần đã xong.
.\.venv\Scripts\python.exe research/evaluation/run_dev_repeat.py --llm openai --yes --out data/ablation/dev-04 --resume

# Tạo phiếu từ lô dev-02 đã hoàn tất; không gọi API, không cần chạy lô mới ở trên.
.\.venv\Scripts\python.exe research/evaluation/build_rating_packet.py --outputs data/ablation/dev-02/outputs.jsonl --raters r1 r2 `
    --compare full:no_bkt full:heuristic full:no_kg full:no_rag full:rule_policy --out data/rating/dev-02
# Lô có baseline: thêm cặp full:socratic_llm vào --compare.

# Lô chạy trên bộ tình huống đã replay (run_ablation.py --scenario-set): đưa đúng file đó. Script so dấu
# vân tay từng tình huống (run.scenario_fingerprints trong summary.json của lô) với tình huống hiện tại và
# dừng nếu khác: bài làm, ngữ cảnh hay đề đã đổi, sai --scenario-set, hoặc lô không có summary.json.
.\.venv\Scripts\python.exe research/evaluation/build_rating_packet.py --outputs data/ablation/ap-01/outputs.jsonl `
    --scenario-set data/scenarios/approved-v1/dev.json --raters r1 r2 --compare full:no_kg --out data/rating/ap-01

.\.venv\Scripts\python.exe -m pytest -q tests/test_ablation.py tests/test_socratic_baseline.py
```
