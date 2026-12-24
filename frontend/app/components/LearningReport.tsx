import type { Report, TopicView, TurnPublic } from "../lib/api-types";
import { fullDate, gradeText, pad, percent } from "../lib/format";
import { SkillEvidence } from "./SkillEvidence";
import { Formula } from "./MathText";

type Problem = { id: string; turns: TurnPublic[]; submits: TurnPublic[]; hints: number; status: { label: string; tone: string } };

function problems(timeline: TurnPublic[]): Problem[] {
  const groups = new Map<string, TurnPublic[]>();
  for (const turn of timeline) groups.set(turn.opportunity_id, [...(groups.get(turn.opportunity_id) || []), turn]);
  return [...groups.entries()].map(([id, turns]) => {
    const submits = turns.filter(t => t.action === "submit");
    const hints = turns.filter(t => t.action === "request_hint").length;
    const correctIndex = turns.findIndex(t => t.action === "submit" && t.assessment.assessment_status === "verified_correct");
    const last = submits[submits.length - 1];
    let status = { label: "Chưa gửi bài", tone: "muted" };
    if (correctIndex >= 0) {
      const helped = turns.slice(0, correctIndex).some(t => t.action !== "submit");
      status = helped ? { label: "□ Đúng sau gợi ý", tone: "assisted" } : turns[correctIndex] === submits[0] ? { label: "■ Tự làm đúng", tone: "done" } : { label: "■ Tự sửa đúng", tone: "done" };
    } else if (last?.assessment.assessment_status === "verified_incorrect") status = { label: "Chưa đúng", tone: "wrong" };
    else if (last) status = { label: last.assessment.assessment_status === "needs_clarification" ? "Cần viết rõ hơn" : "Chưa xác minh", tone: "muted" };
    return { id, turns, submits, hints, status };
  });
}

function attemptLabel(turn: TurnPublic, index: number, problem: Problem) {
  const a = turn.assessment;
  const before = problem.turns.slice(0, problem.turns.indexOf(turn)).filter(t => t.action === "request_hint").length;
  if (a.assessment_status === "verified_incorrect") return { text: `Lần ${index + 1} · sai${a.first_error_step ? ` ở bước ${a.first_error_step}` : ""}`, wrong: true };
  if (a.assessment_status === "verified_correct") return { text: `Lần ${index + 1} · đúng${before ? ` sau gợi ý ${pad(before)}` : ""}`, wrong: false };
  return { text: `Lần ${index + 1} · ${a.assessment_status === "needs_clarification" ? "cần viết rõ hơn" : "chưa xác minh"}`, wrong: false };
}

export function LearningReport({ report, topic, startedAt, embedded = false, onBack, onHome, onTopics }: {
  report: Report; topic?: TopicView; startedAt?: string; embedded?: boolean; onBack?: () => void; onHome?: () => void; onTopics?: () => void;
}) {
  const list = problems(report.timeline);
  const skill = report.skills.find(s => s.mastery_after !== null) || report.skills[0];
  const before = percent(skill?.mastery_before), after = percent(skill?.mastery_after);
  const title = topic?.title || skill?.title || "Phiên học";
  const headline = before !== null && after !== null ? after > before ? "Tiến thêm một bậc." : after < before ? "Cần ôn thêm một chút." : "Giữ vững nhịp học." : "Thêm một bước luyện tập.";
  const when = report.completed_at || startedAt;
  const minutes = report.completed_at && startedAt ? Math.max(1, Math.round((Date.parse(report.completed_at) - Date.parse(startedAt)) / 60000)) : null;
  const meta = ["Báo cáo phiên", when && fullDate(when), minutes && `${minutes} phút`, topic && gradeText(topic.grade)].filter(Boolean).join(" / ");
  const firstOpen = list.findIndex(p => p.submits.length > 1 || p.status.tone === "wrong" || p.status.tone === "assisted");
  const Heading = embedded ? "h2" : "h1";

  return <article className={embedded ? "report embedded" : "report"}>
    <section className="report-hero"><div className="page report-hero-inner">
      <div className="report-hero-copy">
        {onBack && <button type="button" className="text-link muted" onClick={onBack}>← Lịch sử học tập</button>}
        <p className="eyebrow muted report-meta">{meta}{report.status !== "completed" && " / Phiên chưa kết thúc"}</p>
        <Heading className="hero-title">{title}.<br /><span className="accent">{headline}</span></Heading>
        <p className="report-lede">Em tự làm đúng {report.independent_correct} trong {report.problems_viewed} bài{report.assisted_correct ? `, và đúng thêm ${report.assisted_correct} bài sau gợi ý` : ""}.</p>
      </div>
      {after !== null && <div className="report-mastery">
        <p className="eyebrow muted">Mức nắm vững{skill && report.skills.length > 1 ? ` · ${skill.title}` : ""}</p>
        <p className="mastery-jump">{before !== null && <><span className="was">{before}<small>%</small></span> <span className="arrow" aria-hidden="true">→</span> </>}{after}<small>%</small></p>
        <div className="meter" aria-hidden="true"><span style={{ width: `${after}%` }} />{before !== null && <span className="before" style={{ width: `${Math.min(before, after)}%` }} />}</div>
      </div>}
    </div></section>

    <div className="page report-body">
      <section className="stats" aria-label="Kết quả phiên">{([
        ["Tự làm đúng", report.independent_correct], ["Đúng sau gợi ý", report.assisted_correct],
        ["Lần gửi bài", report.submitted_turns], ["Lần xin gợi ý", report.requested_hints],
      ] as const).map(([label, value]) => <div className="stat" key={label}><p className="v">{pad(value)}</p><p className="l">{label}</p></div>)}</section>

      <section className="report-problems" aria-labelledby="turns-title">
        <div className="section-head">
          <h2 id="turns-title" className="title-lg">Nhìn lại từng bài</h2>
          <p className="lede">{list.length ? "Bấm vào một bài để xem các bước em đã viết." : "Phiên này chưa có bài nào được gửi."}</p>
        </div>
        {list.map((problem, index) => <details key={problem.id} className="report-problem" open={index === firstOpen}>
          <summary>
            <span className="num">{pad(index + 1)}</span>
            <span className="problem-gist">Bài {pad(index + 1)}<span> · {problem.submits.length} lần gửi{problem.hints ? ` · ${problem.hints} gợi ý` : ""}</span></span>
            <span className={`attempt-status ${problem.status.tone}`}>{problem.status.label}</span>
          </summary>
          {problem.submits.length > 0 && <div className="attempts">{problem.submits.map((turn, i) => {
            const label = attemptLabel(turn, i, problem);
            return <div className="attempt" key={turn.turn_id} id={`report-turn-${turn.turn_id}`} tabIndex={-1}>
              <p className={label.wrong ? "attempt-label wrong" : "attempt-label"}>{label.text}</p>
              <div className="attempt-steps">{turn.steps.map((step, s) => <p key={s} className={turn.assessment.first_error_step === s + 1 && label.wrong ? "wrong" : undefined}><Formula value={step} /></p>)}</div>
              {turn.assessment.evidence.length > 0 && <details className="evidence"><summary>Dữ kiện của bộ chấm ↓</summary><ul>{turn.assessment.evidence.map((fact, j) => <li key={j}><code>{fact}</code></li>)}</ul></details>}
            </div>;
          })}</div>}
        </details>)}
      </section>

      <div className="report-foot">
        <details className="how-to report-how">
          <summary>Xem báo cáo</summary>
          <p>Mức nắm vững là ước lượng thống kê, không phải điểm số. Lượt nộp vẫn nằm trong lịch sử phiên kể cả khi không đủ điều kiện cập nhật mức nắm vững.</p>
          <ul className="report-extra">
            <li>{report.valid_observations} lượt trong phiên được tính vào mức nắm vững</li>
            <li>Trong {report.independent_correct} bài tự làm đúng, có {report.repeat_or_near_correct} bài lặp hoặc gần; các bài này không tạo thêm bằng chứng BKT.</li>
            <li>{report.unverified_submissions} lượt chưa xác minh</li>
            {report.limitations.map(text => <li key={text}>{text}</li>)}
          </ul>
          <SkillEvidence skills={report.skills} />
        </details>
        {(onHome || onTopics) && <div className="report-actions">
          {onHome && <button type="button" className="btn outline" onClick={onHome}>Về tổng quan</button>}
          {onTopics && <button type="button" className="btn" onClick={onTopics}>Chủ đề tiếp theo<span aria-hidden="true">→</span></button>}
        </div>}
      </div>
    </div>
  </article>;
}
