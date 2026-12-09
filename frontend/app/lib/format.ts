import type { ProgressSkill, SessionView, TopicView } from "./api-types";

const TZ = "Asia/Bangkok";
const parts = (iso: string) => Object.fromEntries(new Intl.DateTimeFormat("en-GB", {
  timeZone: TZ, day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
}).formatToParts(new Date(iso)).map(p => [p.type, p.value]));

export const pad = (n: number) => (n < 10 && n >= 0 ? "0" : "") + n;
export const dayMonth = (iso: string) => { const p = parts(iso); return `${p.day}.${p.month}`; };
export const clock = (iso: string) => { const p = parts(iso); return `${p.hour}:${p.minute}`; };
export const fullDate = (iso: string) => { const p = parts(iso); return `${p.day}.${p.month}.${p.year}`; };
export const yearClock = (iso: string) => { const p = parts(iso); return `${p.year} / ${p.hour}:${p.minute}`; };
export const weekday = (date = new Date()) => {
  const name = new Intl.DateTimeFormat("vi-VN", { timeZone: TZ, weekday: "long" }).format(date);
  return name.charAt(0).toLocaleUpperCase("vi") + name.slice(1);
};
export const lastActive = (iso: string | null | undefined) => iso ? `${dayMonth(iso)} / ${clock(iso)}` : "Chưa học";
export const relativeDay = (iso: string, now = new Date()) => {
  const day = fullDate(iso);
  if (day === fullDate(now.toISOString())) return `hôm nay, ${clock(iso)}`;
  if (day === fullDate(new Date(now.getTime() - 864e5).toISOString())) return `hôm qua, ${clock(iso)}`;
  return `${dayMonth(iso)}, ${clock(iso)}`;
};

export const topicCode = (topicId: string) => { const code = topicId.replace(/^TOPIC-/, ""); return /^[A-Z]\d\d$/.test(code) ? code : ""; };
export const sessionTopicId = (session: Pick<SessionView, "problem">) =>
  "equation" in session.problem ? "TOPIC-LINEAR-01" : `TOPIC-${session.problem.concept_id}`;
export const findTopic = (topics: TopicView[], topicId: string | undefined) => topics.find(t => t.topic_id === topicId);
export const gradeText = (grade: number | null | undefined) => grade ? `Lớp ${grade}` : "Chủ đề khác";

export const percent = (value: number | null | undefined) => value === null || value === undefined ? null : Math.round(Math.min(1, Math.max(0, value)) * 100);
export const skillPercent = (skill: Pick<ProgressSkill, "mastery" | "status">) => skill.status === "estimated" ? percent(skill.mastery) : null;
export const WEAK = 40;
export const SOLID = 80;

export function recentSentence(recent: boolean[]) {
  if (!recent.length) return "Chưa có lần tự làm nào được ghi nhận.";
  const right = recent.filter(Boolean).length;
  if (right === recent.length) return `Đúng cả ${recent.length} lần tự làm gần nhất. Ôn lại để giữ chắc.`;
  return `Đúng ${right} trong ${recent.length} lần tự làm gần nhất. Luyện thêm vài bài để chắc hơn.`;
}

export const SESSION_STATUS: Record<string, { label: string; tone: string; cta: string }> = {
  active: { label: "● Đang học", tone: "live", cta: "Học tiếp" },
  paused: { label: "Tạm dừng", tone: "muted", cta: "Học tiếp" },
  completed: { label: "Đã xong", tone: "done", cta: "Báo cáo" },
};
export const sessionStatus = (status: string) => SESSION_STATUS[status] || SESSION_STATUS.paused;
