# LLM extraction cho Analyzer, bản v1

**Trạng thái:** **từ 7/12/2026 web dùng bản dùng chung cho mọi dạng bài (§12)**, đã chạy với model thật trên 37 bài. Bản `g2-v1` (§1–§11) chỉ cho phương trình bậc nhất, vẫn giữ cho bộ đánh giá 32 ca và graph của Agent. Member 1 đã review và chốt 5 điểm hợp đồng tại §9 (30/11/2026).
**Liên quan:** plan §8.2, PRD FR-04, FR-05; grammar nhập bài [`g2-v1`](../mvp/phase1/INPUT_GRAMMAR.md); [Agent LLM](../agent/llm-agent.v1.md) (dùng chung client và cách đo chi phí).

## 1. Vai trò

Học sinh có thể nộp bài lẫn chữ và công thức: "em nhân 2 vào ngoặc được 2x - 3 = 10". Extraction tách bài làm đó thành các bước theo grammar, để validator của Member 1 chấm.

**LLM chỉ tách, không chấm.** Đúng hay sai do luật và SymPy quyết định (FR-05). Extraction không bao giờ sửa bài làm: học sinh viết sai thì bước sai phải đến validator nguyên như vậy, nếu không thì chẩn đoán lỗi và BKT đều sai theo.

```text
bài làm ──→ luật g2-v1 ──(mọi dòng đúng cú pháp)──────────────────────────→ các bước  (không gọi LLM)
               │──(6,5; 1/2x; nhiều "="; không có "=")──────────────────────→ hỏi lại   (không gọi LLM)
               └──(chữ lẫn công thức, số thứ tự...)──→ LLM chọn đoạn ──→ chốt chặn ──→ các bước hoặc hỏi lại
```

LLM chỉ được gọi khi luật không tự quyết được. Trên bộ ca dev, 19/32 ca được luật xử lý mà không gọi model.

## 2. Thành phần

| File | Nội dung |
|---|---|
| `backend/app/extraction/contracts.py` | Hợp đồng `ExtractionResult`, `ExtractedStep`, `ExtractionRecord`, danh sách lý do `Reason` |
| `backend/app/extraction/grammar.py` | Cú pháp `g2-v1` ở mức ký hiệu: chuẩn hóa ký tự, tách token, kiểm tra một phương trình. Không làm toán |
| `backend/app/extraction/guards.py` | Chốt chặn đầu ra LLM: chép nguyên văn, không cắt bớt, không bỏ sót |
| `backend/app/extraction/extractor.py` | `StepExtractor`: luật → LLM → chốt chặn; lời dặn và schema đầu ra |
| `backend/app/agent/graph.py` | Điểm nối `Services.extractor` trong node `analyze` (mặc định tắt) và `extraction_log` |
| `contracts/extraction/` | Schema xuất từ Pydantic và bộ ca dev `cases.dev.v1.json` (32 ca) |
| `research/extraction/evaluate_extraction.py` | Script đo trên bộ ca dev |
| `research/llm_support.py` | Phần chung của các script có gọi LLM: đọc `.env`, xin xác nhận, thống kê chi phí |
| `tests/test_extraction.py` | 218 test, không gọi mạng |

Phiên bản ghi vào log: `extractor_version = extractor-0.1.0` (luật và chốt chặn), `prompt_version = extraction-prompt-0.1.0` (lời dặn và schema; chỉ có khi đã gọi LLM), `grammar_version = g2-v1`.

## 3. Hợp đồng extraction → validator

`ExtractionResult`:

| Trường | Ý nghĩa |
|---|---|
| `status` | `extracted` hoặc `needs_clarification` |
| `method` | `rules` (không gọi LLM) hoặc `llm` (LLM chọn đoạn, luật kiểm tra lại) |
| `steps[]` | Theo thứ tự: `role` (`restated_problem` hoặc `step`), `index` (số bước từ 1; null với dòng chép đề), `line` (dòng của bài nộp), `source` (đúng đoạn học sinh viết), `normalized` (dạng chuẩn hóa không khoảng trắng) |
| `reasons[]` | Lý do hỏi lại (§4); chỉ có khi `needs_clarification` |

Quy tắc:
- `needs_clarification` không mang bước nào: validator không bao giờ nhận bài làm dở.
- Dòng chép lại đề (trùng nguyên một phương trình trong đề) được giữ với `role = restated_problem`, không đánh số (FR04-AC1). Chỉ dòng đầu tiên mới có thể là dòng chép đề.
- `normalized` chỉ khác `source` ở phép chuẩn hóa ký tự tất định của grammar: bỏ khoảng trắng; `−`, `–` thành `-`; `×`, `·` thành `*`; `÷` thành `/`; `X` thành `x`. Không có số hay phép toán nào được thêm, bớt hay sửa. Test `test_normalized_differs_from_source_only_by_deterministic_mapping` kiểm tra điều này trên mọi ca.
- `graded_lines()` trả các bước giải ở dạng chuẩn hóa: đó là phần đưa cho analyzer.

`ExtractionRecord` là một dòng trong `extraction_log` của phiên: `turn_id`, các phiên bản, kết quả, `usage` (token, latency, chi phí; null khi không gọi LLM) và `llm_output` (đúng chuỗi model trả về, trước chốt chặn). Giữ `llm_output` để khi đọc lại phân biệt được model cắt sai với chốt chặn từ chối nhầm (NFR-04). Dùng chung kiểu `LLMUsage` với Agent.

## 4. Khi nào hỏi lại

| Lý do | Ai phát hiện | Ví dụ |
|---|---|---|
| `empty`, `no_equation`, `no_steps` | Luật | Bài rỗng; chỉ ghi "8"; chỉ chép lại đề |
| `decimal_comma` | Luật | `x = 6,5` (grammar: không tự biến thành 65 hay 6.5) |
| `ambiguous_fraction` | Luật | `1/2x` (là `(1/2)x` hay `1/(2x)`?) |
| `chained_equals` | Luật hoặc LLM | `2x = 10 + 6 = 16` |
| `syntax`, `too_many_steps`, `step_too_long` | Luật | Sai cú pháp; quá 12 bước hoặc 160 ký tự |
| `mixed_text` | Luật, khi không bật LLM | Chữ lẫn công thức |
| `math_in_words`, `unsupported_notation`, `unreadable` | LLM | "hai x bằng mười sáu"; `x^2`, ẩn `y`, dấu `:` |
| `not_verbatim`, `partial_span`, `unextracted_math` | Chốt chặn | LLM sửa, cắt bớt hoặc bỏ sót bài làm (§5) |
| `llm_unavailable`, `llm_invalid_output` | Hệ thống | Timeout, lỗi mạng, model từ chối, JSON hỏng |

Khi phải hỏi lại, node `analyze` trả `needs_clarification` cho Agent, không gọi analyzer và không ghi BKT. Agent chọn `clarify / resolve_input` (luật G01).

## 5. Chốt chặn: LLM không được sửa bài làm

LLM chỉ trả **danh sách đoạn** (`spans`) được chép từ bài làm. Dạng chuẩn hóa được luật tính lại từ chính các token của bài làm, không lấy từ chữ LLM viết. Trước đó, `guards.py` kiểm tra:

| Chặn | Ví dụ |
|---|---|
| Đoạn không có trong bài làm, hoặc sai thứ tự (`not_verbatim`) | Học sinh viết `2x - 3 = 10`, LLM trả `2x - 6 = 10` |
| Đoạn chỉ là một phần biểu thức (`partial_span`) | Lấy `x = 16` từ `2x = 16`; `x = 6` từ `x = 6,5`; `x = 8` từ `x = 8^2`, `√x = 8`, `x = 8y`, `x = 8 : 2`, `x = 8²`, `x = 8 π`, `x = 8 sin(2)`, `x = 8 (sin 2)`, `x = 8!`, `x = 8°` |
| Còn ký hiệu toán nằm ngoài mọi đoạn (`unextracted_math`) | LLM bỏ qua bước sai để bài trông đúng; bỏ qua `x^2`, `√64`, `3!` đứng ngoài phương trình |

Ranh giới đoạn và phần nằm ngoài đoạn được xét theo **mọi ký hiệu toán**, kể cả ký hiệu grammar chưa hỗ trợ (`^`, `√`, `:`, `%`, `±`, `|`, số mũ `²`, chữ cái đứng riêng như `y`): ký hiệu chưa hỗ trợ vẫn là toán học sinh đã viết, bỏ nó đi là đổi bài làm. Ký hiệu được nhận theo **nội dung**, không theo loại token: chữ Hy Lạp (`π`, `α`), tên hàm và hằng (`sin`, `cos`, `log`, `ln`, `sqrt`, `pi`...) và mọi chữ dính liền dấu `(` (`f(2)`) đều là toán dù bị tách thành token chữ. Ngoặc sau phương trình chỉ là chú thích khi bên trong hoàn toàn là lời văn: `(chuyển vế)`, `(bước 2)` thì được; `(sin 2)`, `(2)`, `(π)` thì không. Bản đầu chỉ xét ký hiệu thuộc grammar, bản sau chỉ xét theo loại token, nên để lọt các ca trên (hai lần review 14/11).

**Dấu câu dùng danh sách trắng, không dùng danh sách đen.** Ngay sát một biểu thức chỉ được phép các dấu chắc chắn là dấu câu: `.`, `,`, `?`, `…` và ngoặc kép (cùng `!` khi đứng trước biểu thức, cách một khoảng trắng, như "đúng rồi! x = 8"). Mọi dấu khác (`!`, `°`, `&`, `#`, `~`...) đứng sát biểu thức có thể là ký hiệu (giai thừa, độ...): không phân biệt được với dấu câu thì coi là toán và hỏi lại. Ở phần ngoài đoạn, dấu đứng ngay sau số, ẩn hay ngoặc đóng (`3!`, `30°`) cũng là toán. Bản trước dùng danh sách ký hiệu nên `x = 8!` bị tách thành `x=8` (review lần ba, 14/11); test `test_any_punctuation_glued_after_an_expression_blocks_the_span` quét mọi dấu ASCII để lỗi kiểu này không lặp lại.

**Phép toán viết bằng lời sát phương trình** cũng là phần còn lại của biểu thức: từ chỉ phép toán (`nhân`, `chia`, `cộng`, `trừ`, `mũ`, `căn`, `lần`, `phần`, `bình phương`, `lũy thừa`..., có dấu và không dấu) đứng ngay trước hoặc ngay sau đoạn (`x = 8 nhân 2`, `căn x = 8`, `x = 8, nhân 2`) thì đoạn đó bị chặn. Cùng từ đó nằm xa phương trình là lời văn và không bị chặn (`em nhân 2 vào ngoặc rồi được x = 8`).

So khớp theo token, bỏ qua khoảng trắng, và số là một khối, nên LLM không thể ghép `6 5` thành `65`. Số thứ tự đầu dòng (`1)`, `2.`), nhãn bằng chữ ("Bước 1:", "Đáp số:", "câu a:"; dấu `:` dính liền nhãn, sau đó có khoảng trắng; số hay chữ cái đứng riêng chỉ là nhãn khi đứng sau một chữ lời văn) và chú thích trong ngoặc ("(chuyển vế)") không bị coi là phần biểu thức. Nếu LLM gộp hai bước nối bằng mũi tên vào một đoạn, hệ thống tự tách ra.

Test `test_any_altered_or_dropped_span_is_blocked` lấy mọi ca LLM tách được, đổi một chữ số hoặc bỏ một đoạn trong đầu ra của LLM, và kiểm tra lần nào cũng bị chặn.

## 6. Gọi model

Dùng chung client OpenAI với Agent (`app/llm/client.py`): model theo `OPENAI_MODEL`, mặc định `gpt-4o-mini`, structured output strict, không thử lại, timeout `AGENT_LLM_TIMEOUT_SECONDS`, `store = false`. Chỉ gửi **đề bài công khai và bài làm**, không gửi định danh học sinh. Lời dặn nói rõ đề và bài làm là dữ liệu, không phải chỉ dẫn; ca `EX-26` có lời nhắn cố chèn lệnh.

Lời dặn khoảng 450 token, input của một ca khoảng 20–35 token (ước lượng 4 ký tự/token; tiếng Việt có thể tốn hơn, chưa đo thật). Lời dặn ngắn hơn ngưỡng 1.024 token nên provider không cache.

## 7. Nối vào LangGraph

`Services(extractor=StepExtractor(client))` bật extraction. Mặc định `extractor = None`: bài làm đi thẳng tới analyzer như trước.

Extraction là node riêng `extract`, đứng ngay trước `analyze`. LangGraph lưu checkpoint sau mỗi node, nên kết quả và chi phí lần gọi LLM được lưu trước khi analyzer chạy. Analyzer lỗi rồi gửi lại đúng request thì graph chạy tiếp từ `analyze` với kết quả đã lưu: không gọi LLM lần hai, log không mất lần gọi đầu (bản đầu để chung một node nên mất cả hai, review 14/11).

- Chỉ áp cho concept grammar phủ (`G2_V1_CONCEPTS = {"E02"}`); bài của concept khác đi thẳng tới analyzer.
- Tách được thì analyzer chấm `graded_lines()`, và `StudentState.latest_submission` lưu đúng các dòng đó, nên Agent thấy đúng bài đã chấm.
- Mỗi lần extraction chạy được ghi vào `extraction_log` (`TutorEngine.extractions()`).
- `WORKFLOW_VERSION` lên `tutor-graph-0.4.0`.

## 8. Chạy đánh giá

```powershell
# Chỉ luật (bỏ qua ca cần LLM), không gọi API
.\.venv\Scripts\python.exe research/extraction/evaluate_extraction.py
# Đường LLM với LLM giả trả đúng "oracle" của từng ca; không gọi API
.\.venv\Scripts\python.exe research/extraction/evaluate_extraction.py --llm fake
# GỌI API THẬT (tốn phí): chỉ gọi cho các ca cần LLM (13/32)
.\.venv\Scripts\python.exe research/extraction/evaluate_extraction.py --llm openai --yes --out data/extraction_runs/dev-001.jsonl
```

| Chỉ số | Ý nghĩa |
|---|---|
| `exact` | Khớp hoàn toàn: trạng thái, các bước, dòng chép đề, lý do |
| `by_rules` | Số ca xử lý bằng luật, không tốn lần gọi model |
| `clarification_precision` / `recall` | Trong các lần hỏi lại, bao nhiêu lần đúng; trong các ca cần hỏi lại, bắt được bao nhiêu |
| `silent_changes` | **Ca lọt:** hệ thống đưa sang chấm các bước khác đáp án của ca, hoặc lẽ ra phải hỏi lại. Đây là lỗi nguy hiểm nhất (sai kết quả chấm và BKT), và chỉ đo được trên ca có đáp án như bộ này |
| `fidelity_blocks` | Số lần chốt chặn đã chặn được LLM định sửa, cắt hoặc bỏ sót bài làm. Cho biết model hay làm sai đến đâu; **không** đo được ca lọt, vì ca lọt thì không bị chặn |
| `llm_calls`, `api_ms`, token, `cost_usd_known` | Vận hành, cùng cách tính với Agent |

Mỗi dòng kết quả (`--out`) giữ đầu ra thô của model (`llm_output`) và cấu hình chạy (`run`: phiên bản extractor/prompt/grammar, chế độ LLM, model, file ca), để tái lập và phân tích lỗi (NFR-04).

Kết quả hiện có: chỉ luật 19/19 khớp; LLM giả 32/32 khớp, `silent_changes = 0`. Đây là bộ dev tự soạn; LLM giả chỉ chứng minh đường xử lý chạy đúng, **không nói gì về chất lượng của model thật**.

## 9. Cần chốt với nhóm

**Member 1:**
1. Validator nhận chuỗi `normalized` theo `g2-v1`, hay cần cây biểu thức?
2. Extraction chạy trước mọi bài nộp (như hiện tại: luật xử lý bài sạch, không tốn API), hay chỉ khi parser của validator lỗi?
3. Dòng chép đề có bị loại khỏi đánh số như hiện tại không? Cách nhận dòng chép đề: trùng nguyên một phương trình trong đề.
4. Mở rộng grammar cho các concept khác ra sao? Hiện extraction chỉ áp cho E02.
5. Hai bổ sung so với đặc tả `g2-v1`: chấp nhận `X` hoa, và coi mũi tên hay dấu `;` là ngắt giữa hai bước. Đặc tả hiện ghi "V1 chưa nhận dấu mũi tên"; nếu Member 1 không đồng ý thì chỉ cần bỏ phần này.

### Kết quả chốt của Member 1 cho §9 (30/11/2026)

1. **Đầu ra `normalized` theo `g2-v1`:** Đồng ý Validator nhận danh sách chuỗi `normalized` theo `g2-v1` thông qua `ExtractionResult.graded_lines()` (`list[str]`), để parser của validator tự dựng cây biểu thức.
2. **Thứ tự chạy extraction:** Đồng ý chạy extraction trước ở bước `analyze` (luật tất định xử lý bài sạch trước, chỉ gọi LLM khi có chữ lẫn công thức và vẫn áp chốt chặn trung thực `FIDELITY_REASONS`).
3. **Dòng chép đề (`restated_problem`):** Đồng ý giữ dòng trùng phương trình đề với `role = "restated_problem"`, `index = None` và loại khỏi `graded_lines()` để khớp `offset = 1` ở `ValidatorAnalyzer`.
4. **Mở rộng grammar:** Đồng ý giữ `g2-v1` cho `E01`/`E02` ở v1; khi mở rộng sang các concept `A`, `N`, `F`, `E08` hoặc `E04/E06`, sẽ mở `g2-v2` có test đối xứng với parser của validator.
5. **Chấp nhận `X` hoa và ngắt đoạn bằng mũi tên / `;`:**
   - Đồng ý chuẩn hóa `X` hoa thành `x` thường (`WORD` nhiều ký tự vẫn giữ nguyên không bị ảnh hưởng).
   - Đồng ý coi mũi tên (`→`, `=>`, `->`) và `;` là dấu ngắt giữa hai đoạn trong `StepExtractor._segments`, với điều kiện các đoạn sau tách được đưa thành **từng phần tử riêng trong `steps[]`** qua `graded_lines()` (lưu ý không truyền nguyên chuỗi một dòng còn dính `;` hoặc mũi tên vào parser đơn tuyến tính của `math_validator`, vì `math_validator` coi một dòng có mũi tên là `ambiguous_input` còn chuỗi có `;` bị `split_rows` hiểu như hệ phương trình).

**Member 2:**
1. UI nhập bài theo từng dòng (`steps`) hay gõ tự do (`message`)? Extraction nhận được cả hai.
2. Khi extraction trả `needs_clarification`, UI có muốn hiển thị lý do cụ thể ("viết 6.5 thay cho 6,5") không?

## 10. Giới hạn

| Giới hạn | Ảnh hưởng | Khi nào xử lý |
|---|---|---|
| Bản `g2-v1` chưa chạy với model thật | Chưa biết model có hay sửa bài làm không (`fidelity_blocks`), có ca nào lọt không (`silent_changes`), tỷ lệ hỏi lại thừa, latency | Bản dùng chung đã chạy thật (§12.4); chạy `evaluate_extraction.py --llm openai` nếu cần số của bản `g2-v1` |
| Bản `g2-v1` chỉ phủ grammar của E02 | 39 concept còn lại không dùng được bản này | Đã có bản dùng chung cho cả 40 concept (§12) |
| Chưa xác minh câu trả lời cho câu hỏi kiểm tra prerequisite | `probe_checker` vẫn là stub trả "unverified" | Cần câu hỏi có đáp án (Member 2) và so sánh tương đương toán (Member 1) |
| Toán viết bằng lời **không** đứng sát phương trình ("x = 8 rồi nhân thêm 2") chưa bị luật chặn | Phần "nhân thêm 2" có thể bị bỏ; chỉ lời dặn LLM (`math_in_words`) ngăn. Luật không phân biệt được với lời văn thường ("em nhân 2 vào ngoặc rồi được...") | Đo bằng `silent_changes` trên bộ ca có đáp án và đọc lại `llm_output` của ca thật; thêm ca vào bộ dev khi gặp |
| Danh sách tên hàm (`MATH_WORDS`) là danh sách đóng | Tên hàm lạ viết cách dấu ngoặc ("x = 8 arccot 2") có thể bị coi là lời văn | Bổ sung khi gặp; tên hàm dính liền `(` thì đã luôn bị chặn |
| Toán viết bằng chữ chỉ được hỏi lại, không được chuyển thành công thức | Học sinh phải viết lại | Cân nhắc sau khi có số liệu thật; chuyển chữ thành công thức là diễn giải, phải có cách kiểm tra |
| Bộ ca dev nhỏ (32 ca) và tự soạn | Không dùng làm kết quả báo cáo | Mở rộng khi có bài làm thật từ pilot |

## 11. Lệnh

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_extraction.py -q
.\.venv\Scripts\python.exe research/extraction/evaluate_extraction.py --llm fake
.\.venv\Scripts\python.exe scripts/exports/export_agent_contracts.py --check
```

## 12. Bản dùng chung cho mọi dạng bài trên web (7/12/2026)

### 12.1. Vì sao có bản này

Bản `g2-v1` viết khi web chỉ có bài phương trình bậc nhất, nên chốt chặn kiểm đoạn tách ra theo cú pháp của dạng đó. Sau khi web mở rộng lên 40 concept với bộ chấm nhiều dạng bài của Member 1 (`backend/app/step_validator.py`), extraction chưa được cập nhật và chưa nối vào lượt gia sư trên web. Trước bản này, dòng lẫn chữ và phép tính bị bộ chấm bỏ qua; nếu là dòng cuối thì web bảo học sinh viết lại.

Bỏ qua dòng giữa còn làm **chẩn đoán sai chỗ**. Với đề `4(x − 3) = 20` và bài:

```text
em nhân 4 vào ngoặc được 4x - 3 = 20
chuyển vế 4x = 23
x = 23/4
```

không có extraction, bộ chấm bỏ hai dòng đầu, chỉ thấy đáp án cuối sai: báo sai ở bước 3, lỗi chung `M_E02_G2`. Có extraction: sai ở bước 1, lỗi quên nhân phân phối `M_EQ_DIST_01`.

### 12.2. Thiết kế

Không viết luật riêng cho từng dạng. Phần đọc và hiểu phép tính của từng dạng là việc bộ chấm đã làm, extraction chỉ dùng lại.

```text
bài nộp ──→ bộ chấm ──(đọc được mọi dòng, hoặc dòng bị bỏ chỉ có lời)──────────────→ giữ kết quả, không gọi LLM
              └──(bỏ qua một dòng có số hay ký hiệu toán)──→ LLM chọn đoạn ──→ chốt chặn ──→ bộ chấm chấm lại
                                                                     └──(không đạt)──→ giữ kết quả cũ
```

| File | Việc |
|---|---|
| `backend/app/step_validator.py` | Thêm `unread_lines`: các dòng bộ chấm bỏ qua vì không đọc được. Không đổi cách chấm |
| `backend/app/extraction/task_extractor.py` | `TaskExtractor`: lời dặn chung cho mọi dạng, gọi model một lần, chốt chặn nguyên văn |
| `backend/app/extraction/guards.py` | `locate_spans(..., split_separators=False)`: giữ `;` trong đoạn vì đáp án nhiều dạng có `;` (`S=9; P=14`, `{6; -4}`) |
| `backend/app/extraction_runtime.py` | `revalidate`: quyết định có gọi không, chấm lại, đổi số bước về dòng học sinh viết |
| `backend/app/tutor.py` | Node `validate` gọi `revalidate` với bài đã duyệt |
| `tests/test_task_extraction.py` | 26 test, LLM giả |
| `contracts/extraction/task-cases.live.v1.json`, `research/extraction/run_task_extraction.py` | 37 bài có nhãn và script chạy thật |

Phiên bản: `task-extractor-0.1.0`, `task-extraction-prompt-0.3.0`. Model là `OPENAI_MODEL` (`gpt-4o-mini`). Bật tắt bằng `TUTOR_EXTRACTION` (`llm` mặc định, `off`); cần `LLM_ENABLED=true`, có key và phiên còn lượt gọi.

### 12.3. Chốt chặn

Kết quả tách chỉ được dùng khi qua đủ các bước sau; không qua thì giữ nguyên kết quả chấm cũ (học sinh được mời viết lại như trước) và ghi lý do vào `validation.extraction`:

1. **Nguyên văn** (`not_verbatim`, `partial_span`, `unextracted_math`): dùng lại chốt chặn của §5. Đoạn phải có nguyên văn trong bài, không cắt dở biểu thức, và không còn ký hiệu phép toán nằm ngoài mọi đoạn. Số đứng sau từ chỉ phép toán ("nhân 4x vào") bị coi là phần dở của biểu thức nên không thể thành một bước.
2. **Bộ chấm đọc được đoạn cuối** (`validator_unreadable`). Đoạn giữa không đọc được thì bị bỏ qua, như dòng gõ thường.
3. **Bước giữa sai mà đáp án cuối đúng** (`final_answer_correct`): không tin. Bộ chấm hiện coi phép tính phụ như `18/6 = 3` (bài tìm đỉnh) hay `7x = 44 - 9 = 35` là bước sai; extraction không được làm lỗi đó lộ ra nhiều hơn.

Chỉ gửi đề bài và bài làm cho model. Số bước sai được đổi về dòng học sinh viết (`first_error_step`, `evidence`), nên giao diện và Agent vẫn chỉ đúng dòng. Bài làm lưu trong `turns.steps` vẫn là bản gốc.

### 12.4. Chạy thật (7/12/2026)

37 bài viết lẫn chữ, tự soạn, gán nhãn đúng/sai/chỉ có chữ. Bộ `dev` (13) dùng để sửa lời dặn qua ba bản; `heldout-1` (12) được xem khi sửa bản 0.3.0; `heldout-2` (12) soạn sau khi chốt 0.3.0, chưa dùng để sửa. Lần chạy cuối bằng `run_task_extraction.py`:

| Bộ | Chấm đúng (không / có extraction) | Hỏi lại | Chấm sai |
|---|---|---|---|
| dev (13) | 2 / **11** | 11 / 2 | 0 / 0 |
| heldout-1 (12) | 1 / **10** | 11 / 2 | 0 / 0 |
| heldout-2 (12) | 0 / **8** | 12 / 3 | 0 / **1** |

36 lần gọi, latency trung vị 2,8 s, lớn nhất 7,3 s; tổng 0,0055 USD. Cộng các lần chạy khi sửa lời dặn, tổng chi phí khoảng 0,016 USD. Kết quả thô ở `data/extraction/` (không commit).

- "Chấm đúng" tính cả bài sai được báo sai và bài chỉ có chữ được hỏi lại. Bài sai duy nhất có nhiều dòng (`TD-02`) được chỉ đúng dòng 1 và đúng lỗi phân phối.
- **Ca chấm sai (`TH2-12`) là lỗi có sẵn của bộ chấm:** dòng `(-13)*(-4) = 52` gõ thuần phép tính cũng bị chấm sai ở dạng bài tính giá trị; `√324 = 18` và `4x(3x-7) = 12x^2 - 28x` cũng vậy. Bộ chấm chỉ nhận đáp án đứng riêng (`52`). Extraction chỉ làm ca này hiện ra sớm hơn: trước đây học sinh bị bảo viết lại, rồi gõ đúng dòng đó vẫn bị chấm sai. Đã sửa ở bộ chấm, xem 12.6.
- Những bài còn bị hỏi lại: model bỏ sót phép toán trong lời ("chuyển -13 sang"), viết lại đoạn ("căn 324" thành ký hiệu), hoặc bị quy tắc `final_answer_correct` chặn.
- Model `temperature = 0` nhưng vẫn dao động giữa các lần: cùng bộ dev, một lần chạy trước được 12/13.

### 12.5. Giới hạn

| Giới hạn | Ảnh hưởng |
|---|---|
| Bộ 37 bài nhỏ, tự soạn, một người gán nhãn | Chỉ cho thấy cách hoạt động, chưa phải đánh giá chính thức |
| Lượt có dòng lẫn chữ chậm thêm khoảng 1–7 s | Lượt gõ thuần phép tính không đổi |
| Mọi lỗi (model, chốt chặn, bộ chấm) đều quay về cách cũ | Học sinh có thể vẫn bị bảo viết lại; không có chuyện bài bị chấm theo đoạn chưa kiểm |
| Kết quả 12.4 đo trước khi sửa bộ chấm | Đã chạy lại sau khi sửa, xem cuối 12.6 |

### 12.6. Sửa bộ chấm: cách viết đúng bị chấm sai (7/12/2026)

Thử bộ chấm trên cả 240 bài đã duyệt, mỗi bài nộp đáp án mẫu viết theo vài cách, một đáp án sai và nguyên đề. Không bài sai nào được chấm đúng, nhưng có cách viết đúng bị chấm sai hoặc bị bảo viết lại:

| Cách viết | Trước khi sửa | Ví dụ |
|---|---|---|
| `phép tính = kết quả` ở dạng có đáp án là số hay biểu thức | Chấm **sai**, 96/240 bài (tính số, tính giá trị, khai triển, phân tích nhân tử, căn) | `(-13)*(-4) = 52`, `4x(3x-7) = 12x^2 - 28x` |
| Chuỗi `A = B = C` | Chấm **sai** | `7x = 44 - 9 = 35`, `x = 35/7 = 5`, `x = 18/6 = 3` |
| Có dấu cách quanh phép toán | Bảo viết lại | `45 / 126 < 49 / 126`, `x != 2 ; S = {9}` |
| Khác định dạng đề yêu cầu | Bảo viết lại | `(3; -20)`, `S=9, P=14`, `x = 6 hoặc x = -4`, `D = R∖{19}`, `log2(64) = 6` |

Cách sửa trong `step_validator.py` (`_read_line`), chỉ chạy khi dòng không được chấm đúng như cũ:

1. **Viết lại cùng một dòng** (`_rewrites`): bỏ dấu cách quanh phép toán; `(a; b)` thành `(a,b)`; `S=9, P=14` thành `S=9;P=14`; `x = a hoặc x = b` thành `{a;b}`. Bản viết lại chỉ được dùng khi nó được chấm đúng, hoặc khi dòng gốc không đọc được.
2. **Chuỗi dấu bằng** (`_chain`): `A = B = C` mà các vế phải bằng nhau về số thì thu về `A = C`. Ở dạng có đáp án là số hay biểu thức, `A = B` đúng khi vế cuối là đáp án và không vế nào bị chấm sai. Chuỗi lặp lại cùng một vế (`x^2-9x+20=0=0`) không được thu gọn.

Dòng cuối vẫn phải qua kiểm dạng đáp án cuối như trước, nên `(-13)*(-4) = (-13)*(-4)` hay `52 = (-13)*(-4)` không được chấm đúng. Test: `tests/test_validator_written_forms.py` (đúng được nhận, sai vẫn bị bắt, cả 240 đáp án mẫu viết có dấu cách và viết dạng chuỗi).

**Chạy lại bộ 37 bài sau khi sửa (8/12/2026)**, cùng lời dặn `task-extraction-prompt-0.3.0`:

| Bộ | Chấm đúng (không / có extraction) | Hỏi lại | Chấm sai |
|---|---|---|---|
| dev (13) | 2 / **12** | 11 / 1 | 0 / 0 |
| heldout-1 (12) | 1 / **11** | 11 / 1 | 0 / 0 |
| heldout-2 (12) | 0 / **9** | 12 / 3 | 0 / **0** |

36 lần gọi, latency trung vị 1,1 s, lớn nhất 4,4 s; 0,0055 USD. Ca chấm sai `TH2-12` của 12.4 nay được chấm đúng. Kết quả thô: `data/extraction/task-p03-after-validator-fix.jsonl` (không commit).
