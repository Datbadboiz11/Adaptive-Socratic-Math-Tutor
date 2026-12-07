"use client";
import { useMemo, useState } from "react";
import type { ProgressSkill, TopicView } from "../lib/api-types";
import { Icon } from "./Icon";

export const gradeLabel = (grade: number | null | undefined) => grade ? `Lớp ${grade}` : "Chủ đề khác";

export function groupByGrade(topics: TopicView[]) {
  const groups = new Map<number | null, TopicView[]>();
  for (const topic of topics) groups.set(topic.grade ?? null, [...(groups.get(topic.grade ?? null) || []), topic]);
  return [...groups.entries()];
}

function topicProgress(topic: TopicView, skills: Map<string, ProgressSkill>) {
  if (!topic.internal_demo_available) return { label: "Chưa hỗ trợ", tone: "neutral" };
  const skill = skills.get(topic.topic_id.replace("TOPIC-", ""));
  if (skill?.status === "estimated" && skill.mastery !== null) return { label: `Nắm vững ${Math.round(skill.mastery * 100)}%`, tone: "success", started: true };
  if (skill && (skill.evidence_count || skill.assisted_correct)) return { label: "Đang luyện", tone: "warning", started: true };
  return { label: "Chưa học", tone: "neutral" };
}

export function TopicCatalogue({ topics, skills, locked, onChoose }: {
  topics: TopicView[]; skills: ProgressSkill[]; locked: boolean; onChoose: (topicId: string) => void;
}) {
  const [search, setSearch] = useState("");
  const [grade, setGrade] = useState<number | null | "all">("all");
  const byConcept = useMemo(() => new Map(skills.map(skill => [skill.concept_id, skill])), [skills]);
  const grades = groupByGrade(topics).map(([value]) => value);
  const query = search.trim().toLocaleLowerCase("vi");
  const results = topics.filter(topic => (grade === "all" || (topic.grade ?? null) === grade) && topic.title.toLocaleLowerCase("vi").includes(query));

  return <>
    <div className="catalogue-toolbar">
      <label className="search-field"><Icon name="search" /><span className="sr-only">Tìm chủ đề</span><input type="search" value={search} onChange={e => setSearch(e.target.value)} placeholder="Tìm tên chủ đề…" /></label>
      <span className="muted" role="status">{results.length} chủ đề</span>
    </div>
    {grades.length > 1 && <div className="grade-filter" role="group" aria-label="Lọc theo lớp">
      <button type="button" aria-pressed={grade === "all"} onClick={() => setGrade("all")}>Tất cả</button>
      {grades.map(value => <button type="button" key={value ?? "other"} aria-pressed={grade === value} onClick={() => setGrade(value)}>{gradeLabel(value)}</button>)}
    </div>}
    {!topics.length && <section className="panel empty-state"><Icon name="book" size={32} /><h2>Chưa tải được chủ đề</h2><p>Kiểm tra kết nối và thử lại sau.</p></section>}
    {!!topics.length && !results.length && <section className="panel empty-state"><Icon name="search" size={32} /><h2>Chưa tìm thấy chủ đề</h2><p>Thử một từ khóa ngắn hơn hoặc xem lại toàn bộ chủ đề.</p><button onClick={() => { setSearch(""); setGrade("all"); }}>Xem tất cả chủ đề</button></section>}
    {groupByGrade(results).map(([value, group]) => {
      const states = group.map(topic => topicProgress(topic, byConcept));
      const started = states.filter(state => state.started).length;
      return <section className="grade-group" key={value ?? "other"} aria-labelledby={`grade-${value ?? "other"}`}>
        <div className="grade-head"><h2 id={`grade-${value ?? "other"}`}>{gradeLabel(value)}</h2><span className="muted">{group.length} chủ đề · đã luyện {started}</span></div>
        <div className="topic-grid">{group.map((topic, index) => <article className="panel topic-card" key={topic.topic_id}>
          <div className="section-head"><span className="topic-icon"><Icon name="book" size={23} /></span><span className={`pill ${states[index].tone}`}>{states[index].label}</span></div>
          <h3>{topic.title}</h3><p>{topic.problem_count} bài tập trong chủ đề</p>
          <details><summary>{topic.tutoring_ready ? "Nội dung đã duyệt" : "Phạm vi thử nghiệm"}</summary><p>{topic.reason}</p></details>
          <button disabled={locked || !topic.internal_demo_available} onClick={() => onChoose(topic.topic_id)}>Chọn chủ đề</button>
        </article>)}</div>
      </section>;
    })}
  </>;
}
