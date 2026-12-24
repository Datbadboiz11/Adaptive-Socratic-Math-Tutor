"use client";
import { useState } from "react";
import type { ProgressSkill, ProgressSummary, SessionView, TopicView } from "../lib/api-types";
import { clock, dayMonth, findTopic, fullDate, gradeText, pad, recentSentence, sessionStatus, skillPercent, SOLID, topicCode, WEAK, weekday, yearClock } from "../lib/format";
import { Icon } from "./Icon";
import { Formula, MathText } from "./MathText";
import { ProblemFormula, showsFormula } from "./ProblemFormula";

export type HistoryEntry = { session_id: string; status: string; created_at: string; updated_at?: string; topic_id?: string };

export const entryTitle = (entry: HistoryEntry, topics: TopicView[], index: number, total: number) =>
  findTopic(topics, entry.topic_id)?.title || `Phiên học ${total - index}`;

function MeterRow({ skill, weakTone = "weak" }: { skill: ProgressSkill; weakTone?: "weak" | "deep" }) {
  const value = skillPercent(skill);
  if (value === null) return <div className="meter dashed" aria-hidden="true" />;
  return <div className={value < WEAK ? `meter ${weakTone}` : "meter"} role="meter" aria-label={skill.title} aria-valuemin={0} aria-valuemax={100} aria-valuenow={value}><span style={{ width: `${value}%` }} /></div>;
}

type Pick = { topic: TopicView; title: string; text?: string; state: string; tone: string; cta: string };
function recommendations(progress: ProgressSummary | null, topics: TopicView[]): Pick[] {
  const picks: Pick[] = [];
  const topicOf = (s: ProgressSkill) => topics.find(t => t.topic_id === `TOPIC-${s.concept_id}` && t.internal_demo_available);
  const skills = progress?.skills || [];
  const estimated = skills.filter(s => skillPercent(s) !== null && skillPercent(s)! < SOLID).sort((a, b) => skillPercent(a)! - skillPercent(b)!);
  for (const s of estimated) {
    const topic = topicOf(s); const value = skillPercent(s)!;
    if (topic) picks.push({ topic, title: s.title, text: recentSentence(s.recent_independent), state: `Nắm vững ${value}%`, tone: value < WEAK ? "main" : "body", cta: value < WEAK ? "Ôn tập" : "Luyện tập" });
  }
  for (const s of skills.filter(s => skillPercent(s) === null && s.evidence_count > 0)) {
    const topic = topicOf(s);
    if (topic) picks.push({ topic, title: s.title, text: `Có ${s.independent_observations}/3 lượt được tính vào mức nắm vững. Cần thêm lượt đủ điều kiện để hệ thống ước lượng.`, state: "Đang luyện", tone: "body", cta: "Học tiếp" });
  }
  const touched = new Set(skills.map(s => `TOPIC-${s.concept_id}`));
  const grades = skills.map(s => topics.find(t => t.topic_id === `TOPIC-${s.concept_id}`)?.grade).filter((g): g is number => typeof g === "number");
  const grade = grades.length ? Math.max(...grades) : Math.min(...topics.map(t => t.grade ?? 99));
  const fresh = topics.filter(t => t.internal_demo_available && !touched.has(t.topic_id)).sort((a, b) => Math.abs((a.grade ?? 99) - grade) - Math.abs((b.grade ?? 99) - grade));
  for (const topic of fresh) picks.push({ topic, title: topic.title, state: "Chưa học", tone: "body", cta: "Bắt đầu" });
  return picks.slice(0, 3);
}

export function Overview({ name, resumable, topics, progress, history, onResume, onTopics, onChoose, onOpen, onProgress, onHistory }: {
  name: string; resumable: SessionView | null; topics: TopicView[]; progress: ProgressSummary | null; history: HistoryEntry[];
  onResume: () => void; onTopics: () => void; onChoose: (topicId: string) => void; onOpen: (entry: HistoryEntry) => void; onProgress: () => void; onHistory: () => void;
}) {
  const topic = resumable ? findTopic(topics, `TOPIC-${resumable.problem.concept_id}`) || findTopic(topics, "TOPIC-LINEAR-01") : undefined;
  const picks = recommendations(progress, topics);
  const skills = (progress?.skills || []).slice(0, 4);
  const now = new Date();
  return <>
    <section className="hero">
      <div className="wide hero-inner">
        <div className="hero-copy">
          <p className="eyebrow muted">{weekday(now)} / {fullDate(now.toISOString())}</p>
          <h1 className="hero-title big">Chào {name}<br /><span className="accent">Mở bài toán tiếp theo</span></h1>
          <div className="hero-current">
            {resumable ? <>
              <p className="eyebrow muted">Bài đang làm{topic ? ` / ${gradeText(topic.grade)} / ${topic.title}` : ""}</p>
              <div className="hero-formula">{"equation" in resumable.problem ? <Formula value={resumable.problem.equation} />
                : showsFormula(resumable.problem) ? <ProblemFormula problem={resumable.problem} /> : <p className="hero-prompt"><MathText text={resumable.problem.prompt} /></p>}</div>
              <p className="hero-hints eyebrow muted"><span className="dots" aria-hidden="true">{[1, 2, 3, 4].map(n => <span key={n} className={n <= resumable.hint_level ? "on" : undefined} />)}</span>
                Gợi ý đã dùng {resumable.hint_level} / 4 · {resumable.status === "paused" ? "phiên đang tạm dừng" : "chờ bước tiếp theo của em"}</p>
            </> : <>
              <p className="eyebrow muted">Chưa có bài đang làm</p>
              <p className="hero-empty">Chọn một chủ đề để bắt đầu. Gia sư sẽ hỏi để em tự tìm ra cách giải.</p>
            </>}
          </div>
          <div className="hero-actions">
            {resumable ? <button type="button" className="btn" onClick={onResume}>Học tiếp<Icon name="arrow" /></button>
              : <button type="button" className="btn" onClick={onTopics}>Chọn chủ đề<Icon name="arrow" /></button>}
            {resumable && <button type="button" className="btn outline" onClick={onTopics}>Chọn chủ đề khác<Icon name="down" /></button>}
          </div>
        </div>
        <div className="hero-art"><img src="/illustrations/hero.svg" width={720} height={640} alt="Quả cầu khung lưới và đồ thị parabol y = x² − 4x + 3" /></div>
      </div>
    </section>

    <div className="wide">
      <section className="stats" aria-label="Số liệu học tập">{([
        ["Phiên học đã lưu", pad(progress?.session_count ?? history.length), null],
        ["Bài đã làm (đã nộp)", pad(progress?.problems_attempted ?? 0), null],
        ["Lần tự làm đúng", pad(progress?.independent_correct_observations ?? 0), progress?.independent_correct ?? 0],
        ["Bài đúng sau gợi ý", pad(progress?.assisted_correct ?? 0), null],
      ] as const).map(([label, value, of]) => <div className="stat" key={label}><p className="v">{value}{of !== null ? <small>/{pad(of)}</small> : null}</p><p className="l">{label}</p></div>)}</section>

      <section className="next" aria-labelledby="next-title" id="next">
        <div className="section-head next-head">
          <h2 id="next-title" className="display">Nên học tiếp<br />Từ chỗ em còn chưa chắc</h2>
        </div>
        {!picks.length && <p className="empty">Chưa tải được chủ đề. Thử tải lại trang sau ít phút.</p>}
        {picks.map((pick, i) => <button type="button" className="next-row" key={pick.topic.topic_id} onClick={() => onChoose(pick.topic.topic_id)}>
          <span className="num">{pad(i + 1)}</span>
          <span className="next-main">
            <span className="next-title">{pick.title}</span>
            {pick.text && <span className="next-text">{pick.text}</span>}
          </span>
          <span className={`next-state ${pick.tone}`}>{pick.state}</span>
          <span className="text-link">{pick.cta} →</span>
        </button>)}
      </section>

      <div className="overview-columns">
        <section className="mastery" aria-labelledby="mastery-title">
          <div className="split-head"><h2 id="mastery-title" className="title-md">Mức độ nắm vững</h2><button type="button" className="text-link plain" onClick={onProgress}>Xem tất cả →</button></div>
          {!skills.length && <p className="empty"><strong>Mỗi bài làm là một dấu mốc</strong>Khi có đủ bằng chứng, mức nắm vững từng kỹ năng sẽ xuất hiện ở đây.</p>}
          {skills.map(skill => { const value = skillPercent(skill); return <div className="mastery-row" key={skill.skill_id}>
            <div className="split-head"><span>{skill.title}</span><span className={value === null ? "mono faint" : value < WEAK ? "mono main" : "mono"}>{value === null ? `${skill.independent_observations}/3 lượt` : `${value}%`}</span></div>
            <MeterRow skill={skill} />
          </div>; })}
        </section>
        <section className="recent" aria-labelledby="recent-title">
          <div className="split-head"><h2 id="recent-title" className="title-md">Gần đây</h2><button type="button" className="text-link plain" onClick={onHistory}>Lịch sử →</button></div>
          {!history.length && <p className="empty"><strong>Chưa có phiên học đã lưu</strong>Khi em bắt đầu học, phiên học sẽ xuất hiện ở đây.</p>}
          <div className="recent-list">{history.slice(0, 3).map((entry, i) => { const status = sessionStatus(entry.status); return <button type="button" className="recent-row" key={entry.session_id} onClick={() => onOpen(entry)}>
            <span><span className="recent-title">{entryTitle(entry, topics, i, history.length)}</span><span className="eyebrow muted">{dayMonth(entry.created_at)} · {clock(entry.created_at)}</span></span>
            <span className={`status ${status.tone}`}>{entry.status === "completed" ? "Báo cáo →" : status.label}</span>
          </button>; })}</div>
        </section>
      </div>
    </div>
  </>;
}

export function HistoryView({ history, topics, locked, onOpen, onNew }: { history: HistoryEntry[]; topics: TopicView[]; locked: boolean; onOpen: (entry: HistoryEntry) => void; onNew: () => void }) {
  const [filter, setFilter] = useState("all");
  const filters = [["all", "Tất cả"], ["active", "Đang học"], ["paused", "Tạm dừng"], ["completed", "Đã xong"]] as const;
  const count = (key: string) => key === "all" ? history.length : history.filter(h => h.status === key).length;
  const rows = history.map((entry, index) => ({ entry, index })).filter(({ entry }) => filter === "all" || entry.status === filter);
  return <div className="page">
    <div className="page-head"><h1 className="display">Lịch sử học tập</h1><button type="button" className="btn" onClick={onNew}>Phiên học mới<Icon name="plus" /></button></div>
    <div className="segments" role="group" aria-label="Lọc theo trạng thái">{filters.map(([key, label]) =>
      <button type="button" key={key} aria-pressed={filter === key} onClick={() => setFilter(key)}><span>{label}</span><span className="seg-count">{pad(count(key))}</span></button>)}</div>
    <section aria-label="Danh sách phiên học" className="history-list">
      {rows.map(({ entry, index }) => { const status = sessionStatus(entry.status); const topic = findTopic(topics, entry.topic_id); return <article className="history-row" key={entry.session_id}>
        <div className="history-date"><p>{dayMonth(entry.created_at)}</p><p className="eyebrow muted">{yearClock(entry.created_at)}</p></div>
        <div className="history-main"><h2>{entryTitle(entry, topics, index, history.length)}</h2><p>{topic ? `${gradeText(topic.grade)}${topicCode(topic.topic_id) ? ` · ${topicCode(topic.topic_id)}` : ""}` : "Phiên học đã lưu"}</p></div>
        <span className={`status ${status.tone}`}>{status.label}</span>
        <button type="button" className="text-link" disabled={locked} onClick={() => onOpen(entry)}>{status.cta} →</button>
      </article>; })}
      {!rows.length && <p className="empty">{history.length ? "Chưa có phiên nào ở trạng thái này." : "Chưa có phiên học đã lưu. Chọn một chủ đề để bắt đầu."}</p>}
    </section>
    <p className="eyebrow muted page-foot">Phiên tạm dừng giữ nguyên bài làm và nháp của em.</p>
  </div>;
}

export function ProgressView({ progress, topics, gradeHint, hasReport, onChoose, onReport }: {
  progress: ProgressSummary | null; topics: TopicView[]; gradeHint?: number | null; hasReport: boolean; onChoose: (topicId: string) => void; onReport: () => void;
}) {
  const skills = progress?.skills || [];
  const total = progress?.independent_observations ?? 0, right = progress?.independent_correct_observations ?? 0;
  const ratio = total ? Math.round(right / total * 100) : null;
  const focus = skills.filter(s => skillPercent(s) !== null && topics.some(t => t.topic_id === `TOPIC-${s.concept_id}` && t.internal_demo_available))
    .sort((a, b) => skillPercent(a)! - skillPercent(b)!)[0];
  return <>
    <section className="band"><div className="page band-inner">
      <h1 className="eyebrow main">Tiến độ của em{gradeHint ? ` / Lớp ${gradeHint}` : ""}</h1>
      <p className="band-lede">Mức nắm vững là ước lượng, không phải điểm số. Một lượt chỉ được tính khi bài được chấm xác nhận, em tự làm ngay lần đầu, chưa dùng gợi ý và bài không lặp hoặc gần giống bài đã làm. Lượt đúng lẫn lượt sai đều được tính; bài sau gợi ý và bài lặp vẫn có trong lịch sử nhưng không làm tăng số lượt này. Tạm dừng rồi học tiếp không xóa lượt đã ghi nhận.</p>
      <div className="stats diamonds">{([
        ["Tỉ lệ tự làm đúng", ratio === null ? "–" : `${ratio}%`, total ? `Đúng ${right} trên ${total} bài được tính` : "Chưa có bài đủ điều kiện tính tỉ lệ"],
        ["Phiên học", pad(progress?.session_count ?? 0), ""],
        ["Bài đã làm (đã nộp)", pad(progress?.problems_attempted ?? 0), ""],
        ["Đúng sau gợi ý", pad(progress?.assisted_correct ?? 0), ""],
      ] as const).map(([label, value, detail]) => <div className="stat" key={label}>
        <span className="diamond" aria-hidden="true" /><p className="v">{value}</p><p className="l">{label}</p>
        {detail && <p className="stat-detail">{detail}</p>}
      </div>)}</div>
    </div></section>
    <div className="page">
      <div className="section-head">
        <h2 className="title-lg">Kỹ năng đã luyện</h2>
        <p className="legend eyebrow"><span><span className="sq right" aria-hidden="true" />Tự làm đúng</span><span><span className="sq wrong" aria-hidden="true" />Tự làm sai</span></p>
      </div>
      {!skills.length && <p className="empty"><strong>Mỗi bài làm là một dấu mốc</strong>Khi em tự làm và bộ chấm xác minh được, kỹ năng sẽ xuất hiện ở đây.</p>}
      {skills.map(skill => { const value = skillPercent(skill); const recent = skill.recent_independent.slice(-3); return <div className="skill-row" key={skill.skill_id}>
        <span className="num">{topicCode(`TOPIC-${skill.concept_id}`) || skill.concept_id}</span>
        <span className="skill-title">{skill.title}</span>
        <div className="skill-meter"><MeterRow skill={skill} /><span className={value === null ? "eyebrow muted" : value < WEAK ? "mono main" : "mono"}>{value === null ? `${skill.independent_observations}/3 lượt` : `${value}%`}</span></div>
        {value === null ? <span className="eyebrow muted skill-recent">Chưa đủ</span>
          : <span className="skill-recent squares" role="img" aria-label={`Lần tự làm gần nhất: ${recent.map(r => r ? "đúng" : "sai").join(", ") || "chưa có"}`}>{recent.map((r, i) => <span key={i} className={r ? "sq right" : "sq wrong"} />)}</span>}
      </div>; })}
      <div className="progress-foot">
        {focus ? <section className="focus" aria-labelledby="focus-title">
          <p className="eyebrow main">Nên ôn trước</p>
          <h2 id="focus-title">{focus.title}</h2>
          <p>{recentSentence(focus.recent_independent)}</p>
          <button type="button" className="btn" onClick={() => onChoose(`TOPIC-${focus.concept_id}`)}>Ôn tập<span aria-hidden="true">→</span></button>
        </section> : <section className="focus"><p className="eyebrow main">Nên ôn trước</p><h2>Chưa đủ dữ liệu</h2><p>Cần ít nhất 3 lần tự làm cho một kỹ năng để biết nên ôn gì trước.</p></section>}
        <section className="how" aria-labelledby="how-title">
          <img src="/illustrations/sphere.svg" width={150} height={150} alt="" />
          <div>
            <h2 id="how-title">Con số này đến từ đâu?</h2>
            <p>Một lượt được tính khi bộ chấm xác minh bài nộp đầu tiên, em chưa xin gợi ý, bài không lặp/gần bài cũ và lời giải đang kiểm tra đúng kỹ năng này. Bài đúng hay sai đều là bằng chứng; bài sai được tính để mức ước lượng có thể giảm. Cần ít nhất 3 lượt như vậy cho từng kỹ năng. Tạm dừng rồi tiếp tục không làm mất bằng chứng đã lưu.</p>
            {hasReport && <button type="button" className="text-link" onClick={onReport}>Báo cáo phiên gần nhất →</button>}
          </div>
        </section>
      </div>
    </div>
  </>;
}
