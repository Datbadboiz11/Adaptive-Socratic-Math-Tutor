"use client";
import { useMemo, useState } from "react";
import type { ProgressSkill, TopicView } from "../lib/api-types";
import { gradeText, pad, skillPercent, SOLID, topicCode, WEAK } from "../lib/format";
import { Icon } from "./Icon";

export const gradeLabel = gradeText;
const THEMES: Record<number, string> = {
  6: "Số nguyên và phân số", 7: "Lũy thừa, căn và biểu thức", 8: "Hằng đẳng thức, phân thức, phương trình",
  9: "Phương trình và hệ phương trình", 10: "Hàm số và tam thức bậc hai", 11: "Mũ và logarit",
};

export function groupByGrade(topics: TopicView[]) {
  const groups = new Map<number | null, TopicView[]>();
  for (const topic of topics) groups.set(topic.grade ?? null, [...(groups.get(topic.grade ?? null) || []), topic]);
  return [...groups.entries()].sort(([a], [b]) => (a ?? 99) - (b ?? 99));
}

type Look = { state: string; tone: string; bar: number; barTone: string; rule: string; cta: string; started: boolean };
function look(topic: TopicView, skill: ProgressSkill | undefined, current: { topicId: string; label: string } | undefined): Look {
  if (!topic.internal_demo_available) return { state: "Chưa hỗ trợ", tone: "muted", bar: 0, barTone: "", rule: "", cta: "Chưa mở", started: false };
  if (current?.topicId === topic.topic_id) return { state: `● Đang học · ${current.label}`, tone: "live", bar: Math.max(10, skillPercent(skill || { mastery: null, status: "insufficient_data" }) ?? 0), barTone: "deep", rule: "main", cta: "Học tiếp", started: true };
  const value = skill ? skillPercent(skill) : null;
  if (value !== null && skill) {
    if (value >= SOLID) return { state: `Vững · ${value}%`, tone: "ink", bar: value, barTone: "", rule: "main", cta: "Ôn lại", started: true };
    if (value >= WEAK) return { state: `Đang luyện · ${value}%`, tone: "body", bar: value, barTone: "", rule: "", cta: "Luyện tập", started: true };
    return { state: `Cần ôn · ${value}%`, tone: "acc", bar: value, barTone: "deep", rule: "acc", cta: "Ôn tập", started: true };
  }
  if (skill && (skill.evidence_count || skill.assisted_correct)) return { state: `Đang luyện · ${skill.independent_observations}/3 lần`, tone: "body", bar: 15, barTone: "grey", rule: "", cta: "Học tiếp", started: true };
  return { state: `Chưa học · ${topic.problem_count} bài`, tone: "body", bar: 0, barTone: "", rule: "", cta: "Bắt đầu", started: false };
}

export function TopicCatalogue({ topics, skills, locked, current, initialGrade, onChoose, onSuggest }: {
  topics: TopicView[]; skills: ProgressSkill[]; locked: boolean; current?: { topicId: string; label: string }; initialGrade?: number | null;
  onChoose: (topicId: string) => void; onSuggest: () => void;
}) {
  const groups = useMemo(() => groupByGrade(topics), [topics]);
  const grades = groups.map(([g]) => g);
  const [picked, setPicked] = useState<number | null | undefined>(undefined);
  const [search, setSearch] = useState("");
  const grade = picked !== undefined && grades.includes(picked) ? picked : grades.includes(initialGrade ?? null) ? initialGrade ?? null : grades[0];
  const byConcept = useMemo(() => new Map(skills.map(skill => [skill.concept_id, skill])), [skills]);
  const query = search.trim().toLocaleLowerCase("vi");
  const shown = query ? groupByGrade(topics.filter(t => t.title.toLocaleLowerCase("vi").includes(query) || topicCode(t.topic_id).toLowerCase().includes(query)))
    : groups.filter(([g]) => g === grade);
  const known = grades.filter((g): g is number => g !== null);

  return <div className="page">
    <div className="page-head">
      <h1 className="display">{topics.length} chủ đề.{known.length > 0 && <><br />Từ lớp {Math.min(...known)} đến lớp {Math.max(...known)}.</>}</h1>
      <div className="topics-search">
        <p className="lede">Học theo lớp của em, hoặc quay về lớp dưới để ôn phần còn chưa chắc.</p>
        <label className="search"><Icon name="search" /><span className="sr-only">Tìm chủ đề</span>
          <input type="search" value={search} onChange={e => setSearch(e.target.value)} placeholder="Tìm chủ đề, ví dụ: phân số" /></label>
      </div>
    </div>
    {grades.length > 1 && <div className="segments tall" role="group" aria-label="Chọn lớp">{groups.map(([g, list]) =>
      <button type="button" key={g ?? "other"} aria-pressed={!query && g === grade} onClick={() => { setPicked(g); setSearch(""); }}>
        <span className="seg-meta">{list.length} chủ đề</span><span className="seg-title">{g ? `Lớp ${pad(g)}` : "Khác"}</span>
      </button>)}</div>}
    {!topics.length && <p className="empty"><strong>Chưa tải được chủ đề</strong>Kiểm tra kết nối và thử lại sau.</p>}
    {!!topics.length && !shown.length && <p className="empty"><strong>Chưa tìm thấy chủ đề</strong>Thử một từ khóa ngắn hơn. <button type="button" className="text-link plain" onClick={() => setSearch("")}>Xem lại theo lớp</button></p>}
    {shown.map(([g, list]) => {
      const looks = list.map(t => look(t, byConcept.get(t.topic_id.replace("TOPIC-", "")), current));
      return <section className="grade" key={g ?? "other"} aria-labelledby={`grade-${g ?? "other"}`}>
        <div className="split-head grade-head">
          <h2 id={`grade-${g ?? "other"}`} className="grade-title">{query ? gradeText(g) : (g && THEMES[g]) || gradeText(g)}</h2>
          <p className="eyebrow">{list.length} chủ đề · đã bắt đầu {looks.filter(l => l.started).length}</p>
        </div>
        <div className="topic-grid">{list.map((topic, i) => { const l = looks[i]; return <article className={`topic ${l.rule}`} key={topic.topic_id}>
          <span className="num">{topicCode(topic.topic_id)}</span>
          <div className="topic-body">
            <h3>{topic.title}</h3>
            <div className={`meter thin ${l.barTone}`} aria-hidden="true"><span style={{ width: `${l.bar}%` }} /></div>
            <div className="topic-foot">
              <span className={`topic-state ${l.tone}`}>{l.state}</span>
              <button type="button" className="text-link" disabled={locked || !topic.internal_demo_available} aria-label={`${l.cta} chủ đề ${topic.title}`} onClick={() => onChoose(topic.topic_id)}>{l.cta} →</button>
            </div>
          </div>
        </article>; })}</div>
      </section>;
    })}
    <aside className="topics-aside">
      <img src="/illustrations/sphere.svg" width={200} height={200} alt="" />
      <div>
        <p className="eyebrow main">Kiến thức nền</p>
        <h2 className="aside-title">Chưa biết bắt đầu từ đâu?</h2>
        <p className="lede">{topics.length} chủ đề nối với nhau bằng quan hệ “cần biết trước”. Khi em vấp vì thiếu kiến thức nền, gia sư đưa em về chủ đề trước đó để ôn, rồi quay lại bài đang làm.</p>
      </div>
      <button type="button" className="btn" onClick={onSuggest}>Gợi ý cho em<span aria-hidden="true">→</span></button>
    </aside>
  </div>;
}
