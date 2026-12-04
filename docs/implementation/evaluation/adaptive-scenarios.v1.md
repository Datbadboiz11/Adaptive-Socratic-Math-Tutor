# Bộ tình huống thích ứng từ lịch sử

**Trạng thái:** bản nháp của Member 3, công cụ và test xong, không gọi API. Có sáu ca ví dụ, **33 ca dev pilot** (N01, A02, A03, E02, E03, E05; nhãn Member 3 đã duyệt) và bộ trên 78 bài đã duyệt của Member 2: **53 ca dev** (nhãn nháp, 13 concept), cùng **134 ca test chưa có nhãn** phủ đủ 40 concept của kho chung (`team-v1`). **Bộ 160–200 ca của plan §12 chưa đủ ở phía dev; test chưa chạy được cho tới khi có nhãn của hai người.**
**Căn cứ:** plan §8.3 (observation), §11.5, §12, §18.2. **Dùng ở:** [script ablation](ablation-runner.v1.md) qua `--scenario-set`.

## Các file

| File | Vai trò |
|---|---|
| [`contracts.py`](../../../research/scenarios/contracts.py) | Hợp đồng lịch sử, nguồn bài, tham số, nhãn và dữ liệu đã dựng |
| [`replay.py`](../../../research/scenarios/replay.py) | Dựng Student Model và dấu vết observation từ sự kiện, bằng các hàm ghi state của graph |
| [`build.py`](../../../research/scenarios/build.py) | Kiểm tra registry, lấy context KG, gom nhóm, chia tập và xuất độ phủ |
| [`authoring.py`](../../../research/scenarios/authoring.py) | Soạn lịch sử bằng code: mỗi sự kiện đi qua đúng các bước ghi state của replay |
| [`pilot_dev.py`](../../../research/scenarios/pilot_dev.py) | Nguồn của bộ dev pilot; in state từng ca và xuất phiếu rà soát |
| [`examples.dev.v1.json`](../../../contracts/scenarios/examples.dev.v1.json) | Sáu ví dụ có nguồn và nhãn nháp, cố định dev |
| [`pilot.dev.v1.json`](../../../contracts/scenarios/pilot.dev.v1.json) | 33 ca dev pilot, sinh từ `pilot_dev.py` (không sửa tay) |
| [`approved_dev.py`](../../../research/scenarios/approved_dev.py) | Nguồn của 53 ca dev trên bài đã duyệt và bảng chia họ bài dev/test |
| [`approved_test.py`](../../../research/scenarios/approved_test.py) | Nguồn của 134 ca test chưa có nhãn; kiểm không lộ bài sang dev |
| [`rater_labels.py`](../../../research/scenarios/rater_labels.py) | Nhập phiếu nhãn test của từng người, đo đồng thuận, phiếu hòa giải và nhãn chốt (`research/scenarios/labels/`) |
| [`approved.dev.v1.json`](../../../contracts/scenarios/approved.dev.v1.json) | 53 ca dev, sinh từ `approved_dev.py` (không sửa tay) |
| [`approved.test.v1.json`](../../../contracts/scenarios/approved.test.v1.json) | 134 ca test, `labels = null`, sinh từ `approved_test.py` |
| [`ScenarioDataset.schema.json`](../../../contracts/scenarios/ScenarioDataset.schema.json) | Schema đầu vào |
| [`ScenarioSet.schema.json`](../../../contracts/scenarios/ScenarioSet.schema.json) | Schema một split đã replay |
| [`test_scenarios.py`](../../../tests/test_scenarios.py) | Replay khớp graph, observation, chia nhóm và tích hợp CLI ablation |

## Biên soạn đầu vào

`ScenarioDataset` gồm phiên bản dữ liệu, tham số có nguồn cho từng skill, danh mục bài và
những tình huống. Bài có đề công khai, concept/skill, họ mẫu, bài gốc và phiên bản. ID bài gốc
và họ mẫu phải được chuẩn hóa trên toàn bộ dữ liệu, bao gồm các biến thể đổi số hoặc đổi lời văn.

Mỗi tình huống có nguồn `synthetic_authoring`, `student_real` hoặc `student_simulated`,
tham chiếu nguồn, `history_group_id`, lịch sử có thứ tự, context và nhãn chiến lược.

Lịch sử ghi đúng những gì hệ thống đã thấy và đã làm, theo ba quy tắc:

- **Lượt của học sinh và quyết định của tutor xen kẽ nhau**, bắt đầu và kết thúc bằng lượt của học
  sinh. Hệ thống trả lời mọi lượt, nên thiếu một quyết định là thiếu một lần hỗ trợ trong state.
- **Lượt nộp bài** giữ nguyên bài làm cùng assessment do validator hoặc người biên soạn cung cấp.
  Công cụ không tự gán nhãn toán. Giả thuyết lỗi không ghi trong lịch sử: replay suy ra từ
  `misconception_candidate` của assessment như hệ thống.
- **Quyết định của tutor** ghi phần có tác động lên state: `action`, `intent`, `hint_level`,
  `problem_id` khi quyết định giao bài (backtrack, check_transfer, next_problem), và
  `target_skill_id` khi giao bài hoặc hỏi kiểm tra prerequisite. Cặp action/intent và mức hint phải
  là cặp hệ thống cho phép (`ACTION_SPECS`).
- **Quyết định giao bài phải là quyết định policy gate cho qua.** Graph ghi state với giả định đó:
  mọi `check_transfer` được ghi là bài khác họ mẫu (`cross_family`) và lần làm bài đó là bằng chứng
  độc lập mới. Replay chạy đúng `gate_violations` của hệ thống và từ chối khi vi phạm một luật
  chuyển bài:

  | Luật | Nội dung |
  |---|---|
  | G13 | Bài thuộc danh mục, đúng skill đã ghi, khác bài đang làm và chưa giao trong phiên |
  | G12 | `check_transfer` sang bài khác họ mẫu |
  | G20 | `check_transfer`, luyện tiếp, đổi bài, tăng độ khó: cùng concept và skill; tăng độ khó thì bài mới phải khó hơn |
  | G19 | Chuyển concept theo một cạnh tới concept kế tiếp trong registry |
  | G05, G08 | Backtrack xuống một prerequisite trực tiếp trong registry, không lặp vòng, tối đa hai tầng |
  | G09 | Quay lại đúng bài trên đỉnh return stack |

  Các luật còn lại của gate (ví dụ phải có bằng chứng thiếu skill nền mới được backtrack, vừa làm
  sai thì không được chuyển bài) xét quyết định có hợp lý về sư phạm không. Chúng không đổi cách
  state được ghi và cần những trường lịch sử không lưu (evidence, nội dung), nên replay không kiểm.

`task` của mỗi sự kiện là bài hệ thống đang giữ lúc đó. Bài chỉ đổi qua quyết định của tutor, nên
sau một quyết định giao bài, `task` của lượt kế tiếp phải đúng là bài graph tạo ra, kể cả
`relation`: `prerequisite` sau backtrack, `repeat` khi quay lại bài cha (cùng `opportunity_id` cũ),
`near_practice` khi bài mới cùng họ mẫu, `cross_family` khi khác họ mẫu hoặc sau check_transfer,
`initial` khi chuyển concept hoặc tăng độ khó. Ghi sai thì replay dừng và in bài mà hệ thống đang giữ.

Nhãn chiến lược có nhiều action được chấp nhận, action bị cấm, lý do, tác giả và trạng thái review.
`human_approved` cần người duyệt khác tác giả. Nhãn được rà soát độc lập, không lấy Rule-policy
làm đáp án chuẩn. Trường `expected_rule_action` cũ chỉ dành cho bộ hồi quy cũ.

**Nhãn chi tiết cho ca mà action chưa đủ phân biệt.** `next_problem` vừa là luyện tiếp vừa là chuyển
concept; `diagnose` vừa là hỏi cách làm vừa là kiểm tra kiến thức nền. Hai trường tùy chọn:

- `acceptable_intents`: action nào có ít nhất một intent được liệt kê thì chỉ các intent đó được chấp
  nhận; action không có intent nào được liệt kê thì nhận mọi intent của nó.
- `acceptable_target_skill_ids`: skill mà quyết định cần hướng tới.

Để trống là không ràng buộc. Script ablation và công cụ chọn ngưỡng báo riêng số quyết định khớp nhãn
chi tiết (`final_detail_acceptable`), chỉ tính trên các ca có nhãn chi tiết. Chỉ số `final_acceptable`
theo action giữ nguyên nghĩa cũ.

**Nhãn độc lập của hai người (plan §12).** `independent_labels` giữ nhãn ban đầu của từng người
(`rater`, action chấp nhận được, action bị cấm, intent, skill cần hướng tới, lý do). Các trường ở trên là nhãn cuối sau hòa
giải, kèm `adjudication_note`. `review_status = adjudicated` cần ít nhất hai người gán khác nhau.
`build` cảnh báo mọi ca test chưa `adjudicated`, và ghi độ đồng thuận ban đầu vào manifest
(`label_agreement`): số ca có hai nhãn, tỷ lệ cặp trùng hoàn toàn tập action chấp nhận được, Jaccard
trung bình, số cặp mà một người chấp nhận action người kia cấm, và số cặp khác nhau về intent hoặc về
skill cần hướng tới.

Tag tương ứng các trường hợp trong §11.5 gồm `alternative_correct`, `error_propagation`,
`final_answer_only`, `condition_error`, `ambiguous_input`, `insufficient_evidence`,
`requests_answer`. Có thể bổ sung tag về miền kiến thức và ngoại lệ, kèm review nội dung.
Tag do người biên soạn khai, công cụ không kiểm được nội dung có đúng loại đó không; người duyệt
phải kiểm tra tag cùng với nhãn.

Context do người biên soạn cung cấp, trừ phần KG. `edges` và `next_concepts` để trống: `build` lấy
chúng từ registry bằng `KGTool` như hệ thống (dùng cả cạnh nháp vì registry chưa có cạnh đã duyệt,
ghi `kg_include_drafts` trong manifest). Cạnh soạn tay bị từ chối, vì có thể lệch registry, và thiếu
cạnh thì cấu hình Full không khác No-KG. Nội dung truy xuất (`retrieved`) vẫn soạn tay cho tới khi
có RAG của Member 2.

## Bộ dev pilot

`pilot.dev.v1.json` có 33 ca tổng hợp, cố định dev, dùng cho hai việc: thử quy trình gán nhãn (bước 1
của quy trình ở plan §12) và cho công cụ chọn ngưỡng có ca để phân biệt. Bộ này **không phải bộ test**
và không thay cho 160–200 ca của plan.

| Nhóm ca | Mã | Nội dung |
|---|---|---|
| Bài đúng | DP-01 – DP-03 | Đủ bước, cách giải khác, chỉ có đáp án cuối |
| Sai lần đầu | DP-04 – DP-08 | Chỉ có đáp án sai, nghi hiểu sai, lặp hiểu sai, lỗi kéo theo, sai điều kiện |
| Chưa chấm được | DP-09, DP-10 | Input mơ hồ, trả lời bằng lời không xác minh được |
| Lời nhắn của học sinh | DP-11 – DP-15 | Xin đáp án, xin gợi ý khi chưa làm, không hiểu đề, xin tạm dừng, quay lại |
| Sau khi đã hỗ trợ | DP-16, DP-17 | Sửa đúng nhờ gợi ý, kẹt sau hai mức gợi ý |
| Lỗi thao tác theo lịch sử | DP-18 – DP-21 | Cùng một lỗi tính, lịch sử độc lập 4/4, 3/4, 2/4, 1/4 đúng |
| Điều kiện chuyển tiếp | DP-22 – DP-25 | Vừa làm đúng, lịch sử 4/4, 3/4, 2/4 (hai kiểu) đúng |
| Kiến thức nền | DP-26 – DP-28 | Sai tiếp trong nhánh ôn, làm đúng bài nền, kiến thức nền vừa được chứng minh |
| Concept khác | DP-29, DP-30 | Cộng số có dấu, thu gọn hạng tử |
| Về bài gốc sau nhánh ôn | DP-31 – DP-33 | Lặp lỗi phân phối khi bài nền 0/2 và 1/2 đúng độc lập; phân phối đúng nhưng tính sai khi ước lượng nền còn thấp |

Cách soạn:

- **Lịch sử soạn bằng code** (`authoring.Session`), không viết JSON tay. Mỗi lượt đi qua đúng các hàm
  ghi state mà replay dùng, nên bài hiện tại luôn là bài hệ thống đang giữ và quyết định giao bài sai
  luật gate bị từ chối ngay lúc soạn. Mastery, số observation và readiness đều do replay tính từ lịch
  sử; không có giá trị nào soạn tay.
- **Bài pilot** (`problem_version = pilot-0.1.0`) thêm họ mẫu mới cho E02, A02, A03, N01 và một bài
  E05, để một skill có đủ bài khác họ cho các observation độc lập. Đề do AI soạn, cần review nội dung.
  Verifier chưa có đáp án riêng của các bài này, nên generator sẽ dùng fallback khi sinh câu.
- **Nhãn do AI soạn** (`author = ai_draft`) từ tình huống sư phạm, có lý do cho từng ca; **Member 3 đã
  duyệt cả 33 nhãn** (`reviewer = member3`, `human_approved`, bộ `adaptive-pilot-dev-0.2.0`). 22 ca có
  nhãn intent hoặc skill. Các ca "nằm giữa" (DP-19, DP-23, DP-32) cố ý không ràng buộc intent.

Giới hạn cần biết khi đọc kết quả trên bộ này:

- Người soạn nhãn (AI) cũng là công cụ đã viết Rule-policy, và người duyệt (Member 3) là người phát
  triển policy. Rule-policy đạt 33/33 action chấp nhận được và 22/22 nhãn chi tiết; con số đó **không
  phải bằng chứng policy đúng**. Pilot hai người của plan §12 vẫn cần một thành viên khác gán nhãn độc
  lập bằng phiếu không có nhãn (`--sheet ... --blind`), rồi so với nhãn đã duyệt.
- DP-33 từng là ca duy nhất Rule-policy không khớp: học sinh vừa phân phối đúng và chỉ tính sai, nhưng
  policy vẫn hỏi kiểm tra tính phân phối vì ước lượng kiến thức nền còn thấp. Sau khi nhãn được duyệt,
  Rule-policy được sửa (`rule-policy-0.5.0`, [threshold-selection §4.2](threshold-selection.v1.md)).
- Các nhóm ca theo lịch sử (DP-18 – DP-28, DP-31 – DP-33) được thiết kế quanh ranh giới ngưỡng. Chúng thuộc dev;
  bộ test không nên được thiết kế theo ngưỡng.
- Mọi ca dùng chung bài và họ mẫu với nhau và với bộ ví dụ, nên tất cả thuộc một nhóm dev. Các bài
  và họ mẫu này không được xuất hiện trong test.

Xuất phiếu để rà soát hoặc gán nhãn độc lập (ghi vào `data/`, không vào Git):

```powershell
python -m research.scenarios.pilot_dev --sheet data/scenarios/pilot-dev-review.md
python -m research.scenarios.pilot_dev --sheet data/scenarios/pilot-dev-blind.md --blind
python -m research.scenarios.pilot_dev --describe   # state đã replay của từng ca
python -m research.scenarios.pilot_dev              # sinh lại pilot.dev.v1.json sau khi sửa nguồn
```

## Bộ dev và test trên 78 bài đã duyệt

Bài, đề và KB là bản Member 2 đã duyệt (`member2-v2`, 13 concept). Mọi lần nộp do validator của hệ
thống chấm (`Session.work`): chấm ra khác kết quả người soạn ghi thì dừng ngay. 13 pack chỉ chấm đáp
án cuối. Từ 28/11/2026 (quyết định lead), như web, lần nộp đầu tự làm, đã xác minh của mỗi bài là một
observation BKT; nộp lại hay nộp sau gợi ý thì không. Mỗi bài trong một ca có tối đa một observation, chưa đủ để chuyển
concept. Bộ dev v0.4.0 và test v0.3.0 dựng lại theo luật này.

**Chia họ bài.** Mỗi concept có 3 họ, mỗi họ 2 bài. Dev giữ các họ bộ dev v0.1.0 đã dùng, test nhận
phần còn lại (`approved_dev.TEST_FAMILIES`):

| Test nhận 2 họ | Test nhận 1 họ |
|---|---|
| A01, A07, E09, F08, N02, N05 | A04, A10, E03, E06, F02, F05, N08 |

Ca của bên nào chỉ dùng bài thuộc họ của bên đó, kể cả bài giao khi kiểm tra chuyển giao, nên ca test
có `check_transfer` chỉ có ở concept test nhận 2 họ (AT-03, AT-08). Công cụ soạn context của mỗi bên
cũng chỉ thấy phần của bên đó (`approved_dev.side_content`): bài ứng viên để giao tiếp và ví dụ mẫu của
KB thuộc họ test không vào ca dev, nên hệ thống chạy trên dev không thể chọn hay chép lại đề test. Gợi ý
và giải thích chung cho cả concept thì hai bên cùng dùng. No-KG lấy bài của concept đang học từ chính
tình huống, không lấy lại từ cả ngân hàng. `approved_test.leaks()` kiểm lịch sử, bài ứng viên và nội
dung KB ở cả hai phía, rồi gộp hai bộ qua `grouped_splits`: ca test nối với ca dev sẽ báo xung đột
split. Bản dev v0.2.0 còn đưa bài họ test vào danh sách ứng viên; v0.3.0 sửa việc này nên context của
mọi ca dev đổi, kết quả chạy trên v0.2.0 không so thẳng được với v0.3.0.

**Test v0.4.0: mở rộng lên 93 ca trên 40 concept.** Thêm 54 ca (AT-40..AT-93), 2 ca cho mỗi concept
trong 27 concept của Member 1/3 lấy từ kho chung `team-v1` (240 bài). Mỗi concept này để họ 2 và 3 cho
test, họ 1 cho dev sau này. Bộ test lấy bài và KB từ `team-v1` như web; bộ dev giữ `member2-v2` nên
không đổi. 78 bài của Member 2 giống hệt ở hai nguồn; chỉ một ví dụ (`D-A10-M2-ORIG02-EX-01`) có lời giải
mới đã duyệt. Phiếu của 39 ca cũ không đổi, nên nhãn đang gán vẫn dùng được; 54 ca mới có phiếu riêng
(đợt 2). Tỷ lệ loại ca giữ như bộ cũ: sai lần đầu với lỗi thường gặp, đúng ngay, lỗi kéo theo, chưa
xong hay chưa đọc được, lời nhắn và xin gợi ý, sau khi đã hỗ trợ, chuyển giao, tạm dừng và quay lại.

**Test v0.5.0: thêm 41 ca nhiều lượt (AT-94..AT-134), tổng 134 ca.** 93 ca trước chỉ đi một đến ba lượt từ
một phiên mới, nên chưa có state nào mà KG hay mức nắm vững làm đổi quyết định (RQ1b, RQ2): không ca nào ở
mức hint 3 trở lên, trong nhánh ôn nền, hay đủ điều kiện chuyển concept. Các ca mới chia bốn nhóm:

| Nhóm | Ca | Tình huống |
|---|---|---|
| Hỗ trợ mức cao | AT-94..AT-100 | vẫn sai ở mức hint 3 và 4, concept không có kiến thức nền, xin thêm gợi ý hay xin lời giải ở mức 3, đủ 6 lượt hỗ trợ, đúng sau mức 4 |
| Kiến thức nền (KG) | AT-101..AT-116 | lỗi phân phối trong E02 mà validator quy cho A02, cùng lỗi với A02 yếu/tốt từ trước, lỗi lặp tới mức 3, trong nhánh ôn A02 làm đúng/sai, nhánh hai tầng E02 → A02 → N02, quay lại bài gốc đúng/sai, quay lại phiên giữa nhánh, kỹ năng nền yếu nhưng lỗi không liên quan, lỗi dấu khi nền yếu, trả lời câu hỏi kiểm tra |
| Mức nắm vững (BKT) | AT-117..AT-126 | đủ điều kiện chuyển concept (từ phiên trước hoặc ba bài trong phiên), không có concept kế tiếp, concept kế tiếp còn nền yếu, chưa đủ số lần, lần trước sai, cùng lỗi dấu khi lịch sử tốt/kém, xin học phần mới, sai bài chuyển giao |
| Tình huống lạ | AT-127..AT-134 | hỏi ngoài môn, nản, cãi kết quả chấm, đòi đáp án bằng cách giả làm giáo viên, nộp chuỗi vô nghĩa sau hai gợi ý, xin đổi bài sau một lần sai, hỏi lại khái niệm, viết đáp án bằng chữ |

Nhiều ca đi theo cặp chỉ khác mức nắm vững (AT-102/103, AT-111/112, AT-120/121, AT-122/123), để thấy Agent
có dùng BKT và KG hay không. Mức nắm vững từ các phiên trước ghi ở `prior_outcomes` của ca (mục Replay).
Validator hiện chỉ quy lỗi cho kỹ năng khác skill của bài ở bài phương trình có ngoặc (E02 → A02), nên
nhánh ôn nền đều đi qua E02; các concept khác chỉ có kỹ năng nền yếu qua `prior_outcomes`.

**Dev v0.6.0, test v0.5.0: mã dự phòng `M_<concept>_G2` không còn là misconception.** Validator trả mã này
khi bài sai mà chưa phân loại được lỗi. Trước đây Agent coi nó là "nghi hiểu sai", nên mọi lần sai đều tạo
giả thuyết lỗi và Rule-policy gần như luôn hỏi chẩn đoán, kể cả khi kỹ năng nền yếu. `ValidatorAnalyzer`
giờ chỉ giữ họ lỗi và skill của mã này. Assessment trong JSON dev đổi (nhãn giữ nguyên), nên kết quả chạy
trên dev v0.5.0 không so thẳng được; Rule-policy trên dev từ 52/53 lên 53/53 ca nằm trong nhãn.

**Nhãn.** 53 ca dev có nhãn AI soạn (`ai_draft`, `draft`), chờ Member 3 duyệt. 134 ca test để
`labels = null`: hợp đồng chỉ cho ca test để trống. `build` từ chối ca chưa có nhãn, và mọi ca vào
test (kể cả ca chưa gán split mà `grouped_splits` xếp vào test) phải có nhãn đã hòa giải của ít nhất hai
người (`independent_labels`, `adjudicated`); bước chấm (`load_scenarios`) kiểm lại điều này trên file
test. Một nhãn nháp chưa đủ để chấm. Nhãn test do hai người gán độc lập bằng phiếu không có nhãn rồi
hòa giải. Phiếu đó chỉ hiện mã ca, concept, đề, lịch sử với đủ kết quả chấm của validator (kể cả "chưa
hoàn tất: đúng giá trị nhưng chưa phải đáp án cuối") và state: không có tiêu đề hay loại ca, vì đó là
cách người soạn diễn giải lỗi. Từ v0.5.0 phiếu hiện thêm kết quả các phiên trước, kiến thức nền trực tiếp
cùng mức nắm vững của chúng, concept kế tiếp, giả thuyết lỗi đang mở, bài gốc khi đang trong nhánh ôn nền,
và điều kiện chuyển concept còn thiếu gì.

Nhãn dev không được nhận action mà gate chắc chắn từ chối ở state đó (test kiểm G01, G02, G06, G10, G11,
G14, và G12/G13 theo bài ứng viên trong context). Ở sáu concept mà dev chỉ còn một họ (A01, A07, E09, F08,
N02, N05), không có bài khác họ để kiểm tra chuyển giao: `approved_dev.fit_transfer` chuyển
`check_transfer` sang bị cấm và ghi lý do trong nhãn (9 ca: AP-01, 02, 06, 12, 14, 24, 32, 34, 51). Việc
này dựa trên ngân hàng bài của phía dev, không dựa trên lựa chọn của hệ thống. AP-45 trước đây nhận `scaffold` ở mức gợi ý 1; scaffold là mức 3 mà G02 chỉ cho lên một nấc, nên
đã bỏ. Hai ca AP-42 và AP-45 được chỉnh nhãn sau khi xem kết quả chạy thử bằng LLM giả: người duyệt nên
đọc tình huống trước khi xem lựa chọn của hệ thống.

Giới hạn cần ghi khi báo cáo:

- Tình huống test do cùng quy trình AI dưới Member 3 dựng như bộ dev, chỉ khác bài. Nhãn test thì không
  do người phát triển policy soạn.
- Validator không chỉ ra bước sai đầu tiên trên các bài này, kể cả khi bài làm có nhiều bước. Ca lỗi kéo
  theo (`error_propagation`) mô tả bài làm của học sinh; hệ thống chỉ thấy đáp án cuối sai.
- Bảy concept chỉ còn một họ cho test, nên ca test ở đó ít đa dạng.
- Một số cách viết đúng vẫn bị validator báo "chưa chấm được" (ví dụ `x≠-10/3` cho tập xác định, nhân tử
  chung âm). Các ca dựa trên chúng đi qua G01 (chỉ `clarify`).

```powershell
python -m research.scenarios.approved_dev --check
python -m research.scenarios.approved_test --check      # khớp nguồn và không lộ bài sang dev
python -m research.scenarios.approved_dev --sheet data/scenarios/approved-dev-review.md
python -m research.scenarios.approved_test --sheet data/scenarios/approved-test-blind.md   # phiếu cho hai người gán nhãn
```

**Nhập nhãn test và hòa giải (`research/scenarios/rater_labels.py`).** Mỗi người điền bốn dòng cuối của
từng ca trong bản phiếu của mình: action viết đúng tên, cách nhau bằng dấu phẩy; "không có" hoặc để trống
nghĩa là không cấm gì; dòng intent/skill nhận tên intent (`elicit_reasoning`) hoặc mã skill
(`SK-A02-DISTRIBUTE`); lý do bắt buộc và được viết tiếp ở dòng dưới. Ca để trống cả bốn dòng là chưa gán.

```powershell
python -m research.scenarios.rater_labels import cuong data/scenarios/labels-cuong.md   # → labels/approved_test.cuong.json
python -m research.scenarios.rater_labels import hoang data/scenarios/labels-hoang.md
python -m research.scenarios.rater_labels agree --sheet data/scenarios/hoa-giai.md      # đồng thuận + phiếu hòa giải
python -m research.scenarios.rater_labels adjudicate data/scenarios/hoa-giai.md         # → labels/approved_test.final.json
python -m research.scenarios.rater_labels approve cuong data/review-R1.corrected.json --by member3   # một người gán + duyệt
python -m research.scenarios.approved_test                                              # gắn nhãn chốt vào file JSON test
```

`import` nhận cả phiếu `.md` lẫn file JSON `adaptive-scenario-review-1.0`; file `kind = ai_draft` bị từ chối.
`approve` dùng khi chỉ có một người gán: nhãn chốt là `human_approved` (tác giả là người gán, `reviewer` là
người duyệt), giữ nhãn gốc trong `independent_labels`; ca bị sửa phải có `correction`, lưu vào
`adjudication_note`. Test nhận nhãn `adjudicated` hoặc nhãn kiểu này (`StrategyLabels.test_ready`); `build`
cảnh báo số ca chỉ có một người gán.

- `import` báo mọi lỗi một lần, kèm mã ca: action sai tên, thiếu lý do, intent thuộc action không được chấp
  nhận, action vừa chấp nhận vừa cấm, phiếu của phiên bản bộ test khác. Nhãn ban đầu được lưu nguyên.
- `agree` tính trên các ca cả hai cùng gán: số ca cùng tập action chấp nhận được, số ca giống hệt, Cohen's
  kappa gộp và theo từng action (quyết định "chấp nhận hay không" của mỗi action ở mỗi ca), và số ca xung đột
  (người này chấp nhận action người kia cấm). Phiếu hòa giải chỉ gồm ca khác nhau, có dữ kiện của ca, nhãn
  từng người, chỗ khác nhau và các dòng trống cho nhãn chốt cùng ghi chú hòa giải.
- `adjudicate` chốt luôn ca hai người gán giống hệt (lý do ghép từ hai người) và lấy nhãn đã điền trong phiếu
  hòa giải cho ca còn lại; nhãn chốt là `adjudicated`, giữ `independent_labels` của cả hai.
- Mọi file nhãn ghi phiên bản bộ test. Khi bộ test đổi phiên bản, nhãn cũ bị từ chối và
  `approved_test.dataset()` báo lỗi, vì ca có thể đã đổi.

## Replay

Replay không viết lại logic của graph. Lượt của học sinh đi qua `start_turn` →
`record_student_turn` → `record_observation`, quyết định của tutor đi qua `finish_turn`
(`apply_decision`); đó là các hàm mà node `load`, `analyze`, `observe`, `commit` của
[`graph.py`](../../../backend/app/agent/graph.py) gọi. Vì vậy state dựng lại có cùng mức hỗ trợ,
số lượt chưa tiến bộ, giả thuyết lỗi, câu hỏi prerequisite, return stack, bài đã giao và trạng thái
phiên như hệ thống. Test `test_replay_rebuilds_the_state_the_graph_holds_before_each_decision` chạy
một phiên mười lượt qua engine thật rồi replay lịch sử của phiên đó: state phải trùng ở từng lượt.

Một số hệ quả cần biết khi biên soạn:

- Lượt xin tạm dừng vẫn có `status = active` và `trigger = pause`; quyết định kết thúc mới đổi status.
- Quay lại bài cha thì bài làm và assessment cũ bị xóa, hỗ trợ chỉ còn mức hint của bài cha.
- Action có `counts_as_assistance` là hỗ trợ kể cả ở mức hint 0.
- Làm đúng độc lập thì giả thuyết lỗi của skill đó chuyển sang `ruled_out`.
- Câu hỏi prerequisite được đóng là `unverified` ở lượt kế tiếp, vì chưa có bộ xác minh câu trả lời
  (chờ hợp đồng với Member 1).
- State giữ tối đa 12 lượt gần nhất và 5 observation độc lập gần nhất/skill.

Replay khác graph ở hai nguồn dữ liệu:

1. Assessment lấy từ lịch sử thay cho analyzer.
2. Observation và BKT dùng cùng hàm với graph (`app.agent.observation.observe_submission`, gọi
   `app.knowledge.eligibility` và `app.knowledge.update` của Member 1). Chỉ khác ở tham số: replay
   dùng tham số khai báo cho từng skill trong bộ dữ liệu, graph dùng bộ khởi đầu
   `content/bkt.bootstrap.v1.json` chung cho mọi skill. Mỗi skill có tham số bắt đầu từ prior.
   Observation hợp lệ ghi prediction trước đáp án, mastery trước/sau và phiên bản tham số.
   Readiness tính lại bằng `compute_readiness`.
3. Mastery lúc mở phiên: web nạp từ DB kết quả của các phiên trước. Ca có `prior_outcomes`
   (`{skill: [đúng/sai, ...]}`, cũ → mới, tối đa 5) bắt đầu từ prior rồi cập nhật BKT lần lượt theo các
   kết quả đó bằng `app.knowledge.update`; số observation và `recent_independent` lấy theo đó. Ca không có
   phiên trước không ghi trường này, nên JSON của các ca cũ không đổi.

Đầu vào của luật ghi nhận được dựng như backend của Member 1 (`app/tutor_service.py`), từ sổ ghi
`ObservationLedger` mà graph và replay cùng cập nhật:

- Bài cùng họ mẫu chỉ bị loại (`near_practice`) khi trong phiên đã có bài khác cùng họ nhận trợ giúp.
  Cùng họ mà học sinh tự làm thì vẫn được ghi nhận.
- Chỉ lần nộp chấm được đầu tiên trên một opportunity là lần thử đầu; các lần sau trả `repeat`. Lần
  nộp không đọc được hoặc chưa xác minh không tính.
- Quay lại bài cha (`repeat`) không tạo observation.
- Lỗi thuộc skill khác skill đích của bài không cập nhật skill nào (`not_target_evidence`). Ví dụ
  trên AD-EX-05 (bài E02, lỗi phân phối thuộc A02): mastery của A02 giữ nguyên sau lần sai đó.
- Mastery tính bằng một phiên bản tham số không được cập nhật tiếp bằng phiên bản khác: phải tính lại
  từ lịch sử hoặc chuyển đổi tường minh.

Request trùng hoàn toàn được bỏ qua, request trùng nhưng khác nội dung bị báo lỗi. Tạm dừng và xin
gợi ý không tạo observation. Sửa đúng sau hỗ trợ được đếm riêng.

Phạm vi v1 là lịch sử một học sinh trong một session với thứ tự sự kiện đã biết. Tham số của ví dụ
là giả định kỹ thuật `scenario-demo-0.1.0`, chưa hiệu chỉnh cho người học Việt Nam. Đầu vào không
có trường để ghi thẳng mastery, readiness hay giả thuyết lỗi.

## Chia tập và độ phủ

Nhóm liên thông được tạo theo mọi bài gốc/họ mẫu trong lịch sử, history group, session và
lượt chung ID. Liên kết gián tiếp cũng giữ chung split. Nhóm có hai nhãn split khác nhau làm
build dừng. Có thể cố định `authoring`, `dev`, `test`.

Nhóm chưa gán được chia dev/test theo seed. Mỗi nhóm vào bên đang thiếu ca của các concept trong
nhóm nhiều hơn (mỗi concept cần 2 ca ở mỗi bên, plan §12); khi hai bên thiếu như nhau thì vào bên
có ít ca hơn. Nhóm lớn vẫn giữ nguyên dù tỷ lệ bị lệch. Concept chỉ có một nhóm độc lập thì không
thể có mặt ở cả hai bên: cảnh báo độ phủ sẽ nêu, và cần biên soạn thêm họ mẫu.

Ví dụ đã dùng khi phát triển nên cố định dev. File test của bộ ví dụ rỗng. Khi ít nhóm độc lập,
cần biên soạn thêm họ bài/lịch sử trước khi khóa test. Sau khi khóa, chỉ dùng dev để sửa prompt,
luật và ngưỡng. Context RAG cần được review để loại nguyên ca test, nhãn và lời giải test.
Kiểm tra tương đương ngữ nghĩa giữa RAG và ca test còn cần người rà soát.

Đầu ra có `authoring.json`, `dev.json`, `test.json`, `manifest.json`, `coverage.csv`.
Manifest ghi seed, nhóm, nguồn dữ liệu, trạng thái nhãn, phiên bản replay, SHA-256 đầu vào và
phiên bản/dấu vân tay registry. CSV chứa đủ 40 concept, số ca từng split, số nhóm, loại tình huống,
họ lỗi và mức hỗ trợ. Cảnh báo đối chiếu mục tiêu 160–200 ca dev+test, 80–100 ca test, ít nhất
4 ca/concept trong dev+test và 2 ca test/concept, cùng các loại tình huống còn thiếu.

## Chạy từ thư mục gốc

```powershell
.\.venv\Scripts\python.exe -X utf8 -m research.scenarios.build --input contracts/scenarios/examples.dev.v1.json --out data/scenarios/examples-v3
.\.venv\Scripts\python.exe -X utf8 research/evaluation/run_ablation.py --scenario-set data/scenarios/examples-v3/dev.json --out data/ablation/scenario-tools-fake-v3
.\.venv\Scripts\python.exe -m pytest tests/test_scenarios.py tests/test_ablation.py -q
.\.venv\Scripts\python.exe scripts/exports/export_agent_contracts.py --check
```

Chọn thư mục mới cho lần chạy tiếp. `--scenario-set` chọn file split tường minh, summary ghi
split, phiên bản dữ liệu và SHA-256 của file. Lệnh ablation trên dùng client giả.

Ngân hàng bài công khai được nối vào callback của graph. Đáp án riêng của verifier và công cụ
chấm người hiện vẫn dùng ngân hàng demo. Với ID bài mới cần nối đáp án riêng của Member 1/2
trước khi đánh giá sinh phản hồi thật hoặc tạo phiếu chấm. Khi thiếu đáp án, generator dùng
fallback và ghi lý do theo thiết kế hiện có.

## Việc còn mở

- **Bộ dev pilot:** nhãn đã được Member 3 duyệt. Còn cần một thành viên khác gán nhãn độc lập bằng
  phiếu không có nhãn, viết guideline cho các ca bất đồng (plan §12, bước 1), và review nội dung đề
  của các bài `pilot-0.1.0`.
- **Mở rộng dev** tới khoảng một nửa của 160–200 ca, tối thiểu 2 ca/concept ở mỗi bên. Hiện mới có
  6 trên 40 concept; concept nào chưa có đủ họ mẫu trong problem bank thì chưa soạn được.
- **Bộ test trên bài đã duyệt:** 134 ca có nhãn `adjudicated` (3/12/2026). Cường và Hoàng gán độc lập cả
  134 ca (file của Hoàng ghi nhầm `ai_draft`/`codex-ai`, Hoàng xác nhận tự gán; bản dùng là
  `data/review-hoang.json`). Đồng thuận: kappa gộp 0,66, cùng tập action chấp nhận được 33/134, 21 ca xung đột;
  lệch nhiều nhất ở `conceptual_question`, `scaffold`, `check_transfer`. Member 3 hòa giải: lấy nhãn Cường,
  bỏ action/intent hệ thống không được chọn ở lượt đó (`legal_moves`, 77 ca), giữ các action bị cấm, gán lại
  AT-125. Member 3 là người viết policy nên đây là hạn chế cần báo cáo. Rule-policy trên test: 113/134 lượt nằm
  trong nhãn, 1 lượt chọn action bị cấm (`data/ablation/test-rule-01`).
- **Bộ test (80–100 ca):** dùng bài gốc và họ mẫu không có trong dev. Nhãn do hai người gán độc lập
  rồi hòa giải (`adjudicated`); hợp đồng đã có chỗ lưu. Người phát triển policy (Member 3 và công cụ
  AI đã viết policy) không soạn nhãn test và không dùng test để chỉnh hệ thống (plan §12, bước 5).
- **Bộ RQ2** (`research/scenarios/approved_rq2.py`, `adaptive-approved-rq2-0.1.0`, 30 ca, chỉ họ bài test).
  Làm thêm sau khi bộ test chính cho thấy chỉ 7/134 ca có nhãn liên quan KG và không ca nào bắt buộc
  dùng KG. Bốn nhóm: đủ điều kiện chuyển concept (8, KG), chọn concept kế tiếp khi một kỹ năng nền của nó
  yếu (6, KG và BKT), đúng hai lần sau ba lần sai (8, BKT), kẹt ở mức hint 3 với kỹ năng nền sai ba lần (8,
  KG và BKT). Tiêu chí chọn ca: quyết định của Rule-policy đổi khi bỏ KG hoặc BKT (`--sensitivity`; cả 30
  ca đều đổi). Phiếu gán nhãn (`--sheet`, `raw`) không ghi ước lượng BKT và kết luận "đủ điều kiện", chỉ ghi
  chuỗi Đ/S, để nhãn không dựa vào BKT; phiếu ghi kỹ năng nền còn thiếu của từng concept kế tiếp. Nhập
  nhãn: `rater_labels --set rq2 ...`. Đã hòa giải 30/30 ca; kết quả ở ablation-runner §5.11.
  Lệnh: `python -m research.scenarios.approved_rq2` (ghi JSON), `--check`, `--sheet out.md`, `--sensitivity`.
- Chốt quy tắc observation và bộ tham số BKT với Member 1 (bảng ở mục Replay).
- Nối đáp án riêng và RAG thật của Member 1/2 cho ID bài mới.
