"use client";
import type { RefObject } from "react";
import type { SessionView, TopicView } from "../lib/api-types";
import { gradeText, pad } from "../lib/format";
import { Icon } from "./Icon";
import { Formula, MathText } from "./MathText";
import { ProblemFormula } from "./ProblemFormula";
import { ThinkingNote, TutorTurn } from "./TeachingFeedback";

type Problem = SessionView["problem"];
export type SessionAction = "pause" | "next" | "finish" | "request_hint" | "request_explanation" | "request_example";

const MOVE_LABELS: Record<NonNullable<SessionView["move"]>, string> = {
  review_prerequisite: "Đang ôn kiến thức nền", return_to_parent: "Đã quay lại bài gốc", advance_concept: "Chủ đề mới",
};
const answerFormats: Record<string, string> = {
  numeric: "Nhập một giá trị số.", evaluate: "Nhập giá trị chính xác. Có thể viết phân số bằng dấu /.",
  fraction_compare: "Nhập hai phân số đã quy đồng với dấu <, > hoặc = ở giữa.",
  number_conversion: "Nhập đúng dạng đề yêu cầu. Dùng / cho phân số và % cho phần trăm.",
  polynomial: "Nhập đa thức đã khai triển và thu gọn, chẳng hạn dùng x*x hoặc x^2 cho số mũ hai.",
  factored_polynomial: "Nhập dạng tích, đặt đa thức còn lại trong ngoặc.",
  rational_operation: "Nhập tử|mẫu;{các giá trị bị loại}. Dùng | để ngăn tử với mẫu.",
  word_equation: "Nhập x; đơn vị; nguyên dương; phương trình.",
  quadratic_roots: "Nhập biệt thức;{các nghiệm}. Dùng sqrt(n) cho căn chính xác hoặc {} khi tập nghiệm rỗng.",
  linear_elimination: "Nhập hai hệ số nhân và cặp nghiệm theo mẫu m,n;(x,y).",
  function_domain: "Dùng ký hiệu khoảng, chẳng hạn [a,+∞), hoặc viết R∖{a} khi loại a.",
  quadratic_vertex: "Nhập cặp (hoành độ,tung độ).", quadratic_axis: "Nhập phương trình trục theo mẫu x = số.",
  exponent_numeric: "Nhập cơ số^số mũ = giá trị; tập xác định. Dùng R cho tập số thực.",
  square_root: "Nhập căn bậc hai số học đã rút gọn, chẳng hạn 7/8 hoặc sqrt(2).",
  rational_simplify: "Nhập tử|mẫu; {các giá trị bị loại}, chẳng hạn 2|1; {-5}.",
  rational_equation: "Nhập x!=các giá trị bị loại; S={các nghiệm}. Dùng x!=none nếu không có giá trị bị loại.",
  linear_substitution: "Nhập biến; số phương trình dùng để thế; cặp nghiệm (x,y), chẳng hạn x; 1; (2,3).",
  linear_function_sign: "Nhập x=nghiệm; positive:x>nghiệm; negative:x<nghiệm. Chọn chiều dấu theo đề.",
  quadratic_sign: "Nhập roots={nghiệm}; signs=dãy dấu; solution=khoảng nghiệm nếu đề hỏi bất phương trình.",
  special_factoring: "Nhập biểu thức đã phân tích thành nhân tử, dùng dấu * và ngoặc.",
  product_equation: "Nhập tập nghiệm trong ngoặc nhọn, phân cách bằng dấu phẩy hoặc chấm phẩy; dùng {} nếu vô nghiệm.",
  vieta: "Nhập S=...; P=..., x=..., hoặc phương trình đã khai triển bằng 0 theo yêu cầu đề.",
  quadratic_monotonic: "Nhập khoảng đồng biến và nghịch biến theo dạng khoảng trong đề.",
  slope_intercept: "Nhập a=hệ số góc; b=tung độ gốc, theo mẫu a=-1/2; b=5.",
  linear_inequality: "Nhập bất đẳng thức nghiệm, chẳng hạn x<6 hoặc -4>=x.",
  log_value: "Nhập giá trị logarit đã tính ở dạng số hoặc phân số tối giản.",
  exp_log_equation: "Nhập nghiệm dạng x=..., hoặc biểu thức mũ/logarit bằng giá trị theo yêu cầu đề.",
};
function answerHelp(problem: Problem) {
  if (!("task" in problem)) return "Mỗi dòng một bước biến đổi. Bộ chấm kiểm tra lần lượt từng dòng.";
  const format = problem.task.kind === "exponent_numeric" && problem.task.expression.startsWith("base;")
    ? "Nhập R hoặc ‘không phải hàm số mũ’ theo yêu cầu của đề." : answerFormats[problem.task.kind];
  return `Mỗi dòng một bước, dòng cuối là đáp án. ${format || "Nhập theo định dạng trong đề."}`;
}

export function problemNumber(session: SessionView) {
  const seen = new Set(session.turns.map(t => t.opportunity_id));
  seen.add(session.current_opportunity_id);
  return seen.size;
}

function HintDots({ level }: { level: number }) {
  return <span className="dots" aria-hidden="true">{[1, 2, 3, 4].map(n => <span key={n} className={n <= level ? "on" : undefined} />)}</span>;
}

export function sessionCrumb(session: SessionView, topic?: TopicView) {
  const total = topic?.problem_count;
  return `${topic ? gradeText(topic.grade) + " / " : ""}Bài ${pad(problemNumber(session))}${total ? ` / ${pad(total)}` : ""}`;
}

export function LearnSession({ session, title, topic, draft, setDraft, dirty, locked, thinking, feedbackRef, onSubmit, onSaveDraft, onAction, onResume, onTopics }: {
  session: SessionView; title: string; topic?: TopicView; draft: string; setDraft: (value: string) => void; dirty: boolean; locked: boolean; thinking: boolean;
  feedbackRef: RefObject<HTMLDivElement | null>; onSubmit: () => void; onSaveDraft: () => void; onAction: (action: SessionAction) => void; onResume: () => void; onTopics: () => void;
}) {
  const active = session.status === "active";
  const approved = "task" in session.problem;
  const current = session.turns.filter(t => t.opportunity_id === session.current_opportunity_id);
  const earlier = session.turns.filter(t => t.opportunity_id !== session.current_opportunity_id);
  const send = () => { if (!locked && active && draft.trim()) onSubmit(); };

  const tools = (compact: boolean) => session.tutoring_enabled && <div className={compact ? "tools tools-compact" : "tools tools-wide"}>
    <div className="tools-row">
      <button type="button" className="tool primary-tool" disabled={locked || !active} onClick={() => onAction("request_hint")}
        aria-description={`Mức hỗ trợ hiện tại ${session.hint_level} trên 4`}>{compact ? "Gợi ý" : "Xin gợi ý"}<HintDots level={session.hint_level} /></button>
      {approved && <>
        <button type="button" className="tool" disabled={locked || !active} onClick={() => onAction("request_explanation")}>Giải thích{!compact && " khái niệm"}</button>
        <button type="button" className="tool" disabled={locked || !active} onClick={() => onAction("request_example")}>Ví dụ khác</button>
      </>}
      {!compact && session.available_next > 0 && <button type="button" className="tool" disabled={locked || !active} onClick={() => onAction("next")}>Thử bài tiếp ({session.available_next})</button>}
    </div>
    {!compact && <p className="tools-note">Bài làm có dùng gợi ý được ghi nhận riêng với bài tự làm.</p>}
  </div>;

  return <>
    <div className="learn-head"><div className="page learn-head-inner">
      <div className="learn-title">
        <p className="eyebrow"><a href="#topics" onClick={e => { e.preventDefault(); onTopics(); }}>Chủ đề</a> / {sessionCrumb(session, topic)}</p>
        <h1>{title}</h1>
      </div>
      <div className="learn-head-actions">
        {session.status === "paused"
          ? <button type="button" className="btn sm outline" disabled={locked} onClick={onResume}>Tiếp tục phiên</button>
          : <button type="button" className="btn sm outline" disabled={locked || !active} onClick={() => onAction("pause")}>Tạm dừng</button>}
        <button type="button" className="btn sm" disabled={locked} onClick={() => onAction("finish")}>Kết thúc &amp; báo cáo<span aria-hidden="true">→</span></button>
      </div>
    </div></div>

    <div className="page learn-body">
      <div className="learn-left">
        <section className="learn-problem" aria-labelledby="problem-title">
          <div className="split-head">
            <h2 id="problem-title" className="step-label"><span>01</span> Đề bài</h2>
            <span className="eyebrow">{session.move && <span className="move">{MOVE_LABELS[session.move]} · </span>}{session.review_status === "human_approved" ? "✓ Đã duyệt" : "Nội dung thử nghiệm"}</span>
          </div>
          <p className="problem-prompt"><MathText text={session.problem.prompt} /></p>
          {"equation" in session.problem ? <div className="problem-formula"><Formula value={session.problem.equation} /></div> : <ProblemFormula problem={session.problem} />}
          <details className="how-to">
            <summary>Cách viết bài làm ↓</summary>
            <p id="draft-help"><MathText text={answerHelp(session.problem)} /></p>
          </details>
        </section>

        <section className="learn-work" aria-labelledby="work-title">
          {tools(true)}
          <div className="split-head">
            <label id="work-title" htmlFor="draft" className="step-label"><span>02</span> Bài làm của em</label>
            <span className="eyebrow muted save-state">{dirty ? "Chưa lưu thay đổi" : "Nháp đã lưu trên máy chủ"}</span>
          </div>
          <div className="editor">
            <textarea id="draft" className="lined" rows={6} maxLength={2000} value={draft} disabled={!active || locked} aria-describedby="draft-help"
              onChange={e => setDraft(e.target.value)} placeholder="Viết mỗi bước trên một dòng…"
              onKeyDown={e => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); send(); } }} />
            <button type="button" className="send-compact" aria-label="Gửi bài" disabled={locked || !draft.trim() || !active} onClick={send}><Icon name="arrow" size={20} /></button>
          </div>
          <div className="work-actions">
            <button type="button" className="btn sm outline" disabled={locked || !dirty || !active} onClick={onSaveDraft}>Lưu nháp</button>
            <div className="work-send">
              <span className="eyebrow muted">Ctrl + Enter</span>
              <button type="button" className="btn send-wide" disabled={locked || !draft.trim() || !active} onClick={send}>{session.tutoring_enabled ? "Gửi bài" : "Gửi bài để lưu"}<Icon name="arrow" /></button>
            </div>
          </div>
          <p className="compact-meta">{dirty ? <>Chưa lưu · <button type="button" className="text-link plain" disabled={locked || !active} onClick={onSaveDraft}>Lưu nháp</button></> : "Nháp đã lưu trên máy chủ"}</p>
        </section>
      </div>

      <section className="learn-chat" aria-labelledby="chat-title">
        <div className="split-head chat-head">
          <h2 id="chat-title" className="step-label"><span>03</span> Trao đổi với gia sư</h2>
          <span className="eyebrow muted">Hỏi để em tự tìm ra</span>
        </div>
        {earlier.length > 0 && <details className="earlier">
          <summary>Các bài trước trong phiên ({new Set(earlier.map(t => t.opportunity_id)).size}) ↓</summary>
          <div className="chat">{earlier.map(turn => <TutorTurn key={turn.turn_id} turn={turn} />)}</div>
        </details>}
        <div className="chat" ref={feedbackRef} tabIndex={-1} aria-live="polite" aria-label="Trao đổi với gia sư cho bài hiện tại">
          {!current.length && <article className="turn-tutor">
            <p className="turn-meta"><span className="who"><span className="sq" aria-hidden="true" />Gia sư Mở</span></p>
            <p className="turn-text">{session.tutoring_enabled ? "Em sẽ bắt đầu từ đâu? Viết bước đầu tiên em nghĩ tới. Nếu cần, hãy xin một gợi ý nhỏ." : "Phiên này chỉ lưu trữ bài làm. Phản hồi gia sư không khả dụng cho phiên lưu trữ cũ."}</p>
          </article>}
          {current.map(turn => <TutorTurn key={turn.turn_id} turn={turn} />)}
          {thinking ? <ThinkingNote /> : active && session.tutoring_enabled && current.length > 0 && <p className="tutor-wait">— Gia sư đang chờ bước tiếp theo của em</p>}
          {session.status === "paused" && <p className="tutor-wait">— Phiên đang tạm dừng. Bài làm và nháp vẫn được giữ.</p>}
        </div>
        {tools(false)}
      </section>
    </div>
  </>;
}
