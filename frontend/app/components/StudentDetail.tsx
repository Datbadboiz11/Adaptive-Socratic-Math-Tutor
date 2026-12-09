"use client";
import { useCallback, useEffect, useState } from "react";
import type { AccountView, ProgressSummary, Report, StudentSession, TeacherStudent } from "../lib/api-types";
import { api, ApiFailure } from "../lib/api";
import { clock, dayMonth, pad, relativeDay, sessionStatus, skillPercent, topicCode } from "../lib/format";
import { Icon } from "./Icon";
import { LearningReport } from "./LearningReport";
import { studentStatus, TeacherShell, useStudentActions } from "./TeacherDashboard";

const HYPOTHESIS: Record<string, { label: string; tone: string }> = {
  suspected: { label: "Nghi ngờ", tone: "" }, supported: { label: "Có bằng chứng", tone: "acc" }, ruled_out: { label: "Đã loại trừ", tone: "" },
};
const WEAK = 50;

export function StudentDetail({ account, accountId }: { account: AccountView; accountId: string }) {
  const [student, setStudent] = useState<TeacherStudent | null>(null);
  const [progress, setProgress] = useState<ProgressSummary | null>(null);
  const [sessions, setSessions] = useState<StudentSession[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [openId, setOpenId] = useState("");
  const [loadError, setLoadError] = useState("");
  const base = `teacher/students/${accountId}`;

  const refresh = useCallback(async () => {
    try {
      const [list, summary, rows] = await Promise.all([api<TeacherStudent[]>("teacher/students"), api<ProgressSummary>(`${base}/progress`), api<StudentSession[]>(`${base}/sessions`)]);
      setStudent(list.find(s => s.account_id === accountId) || null); setProgress(summary); setSessions(rows);
    } catch (e) { setLoadError((e as ApiFailure).message); }
  }, [accountId, base]);
  useEffect(() => { refresh(); }, [refresh]);
  const { busy, error, resetPassword, toggleDisabled, dialog } = useStudentActions(refresh);

  const openReport = async (sessionId: string) => {
    setOpenId(sessionId); setReport(null); setLoadError("");
    try {
      setReport(await api<Report>(`${base}/sessions/${sessionId}/report`));
      requestAnimationFrame(() => document.getElementById("session-report")?.scrollIntoView({ behavior: "smooth" }));
    } catch (e) { setLoadError((e as ApiFailure).message); }
  };
  const skillTitle = (topicId: string) => progress?.skills.find(s => `TOPIC-${s.concept_id}` === topicId)?.title;
  const status = student && studentStatus(student);
  const message = error || loadError;
  const opened = sessions.find(s => s.session_id === openId);

  return <TeacherShell account={account}>
    <a className="text-link plain back" href="/teacher">← Lớp của {account.display_name}</a>
    <section className="student-head" aria-labelledby="student-name">
      <div>
        <p className="eyebrow">Học sinh / {student?.username || "…"}{status && <> / <span className={`status ${status.tone}`}>{status.label}</span></>}</p>
        <h1 id="student-name" className="display">{student ? `${student.display_name}.` : "Học sinh"}</h1>
        <p className="lede">{student ? student.last_active_at ? `Học gần nhất ${relativeDay(student.last_active_at)}.` : "Chưa có phiên học nào." : "Đang tải…"}</p>
      </div>
      {student && <div className="student-actions">
        <button type="button" className="btn sm outline" disabled={busy} onClick={() => resetPassword(student)}><Icon name="key" />Đặt lại mật khẩu</button>
        <button type="button" className={student.disabled ? "btn sm outline" : "btn sm danger"} disabled={busy} onClick={() => toggleDisabled(student)}>
          <Icon name={student.disabled ? "unlock" : "lock"} />{student.disabled ? "Mở khóa tài khoản" : "Khóa tài khoản"}</button>
      </div>}
    </section>
    {message && <div className="messages teacher-messages"><div className="alert" role="alert"><Icon name="info" /><div><strong>Chưa tải được dữ liệu</strong><p>{message}</p></div></div></div>}

    {progress && <section className="stats ruled five" aria-label="Số liệu của học sinh">{([
      ["Phiên học", progress.session_count], ["Bài đã làm", progress.problems_attempted],
      ["Lần tự làm được ghi nhận", progress.independent_observations], ["Tự làm đúng", progress.independent_correct], ["Đúng sau gợi ý", progress.assisted_correct],
    ] as const).map(([label, value], i) => <div className="stat" key={label}><p className="num">{pad(i + 1)}</p><p className="v">{pad(value)}</p><p className="l">{label}</p></div>)}</section>}

    <div className="pair">
      <section className="pair-main" aria-labelledby="m-title">
        <h2 id="m-title" className="title-md pair-title">Mức nắm vững theo kỹ năng</h2>
        {!progress?.skills.length && <p className="empty">Chưa có bằng chứng học tập.</p>}
        {progress?.skills.map(skill => { const value = skillPercent(skill); return <div className="skill-line" key={skill.skill_id}>
          <span className="num">{topicCode(`TOPIC-${skill.concept_id}`) || skill.concept_id}</span>
          <span className="skill-line-title">{skill.title}<span className="eyebrow muted">{value === null ? `${skill.independent_observations}/3 lần · chưa đủ dữ liệu` : `${skill.independent_observations} lần tự làm${value < WEAK ? " · cần ôn" : ""}`}</span></span>
          <div className={value !== null && value < WEAK ? "meter deep" : "meter"} aria-hidden="true">{value !== null && <span style={{ width: `${value}%` }} />}</div>
          <span className={`skill-line-pct ${value === null ? "muted" : value < WEAK ? "acc" : ""}`}>{value === null ? "–" : `${value}%`}</span>
        </div>; })}
      </section>
      <section className="pair-side" aria-labelledby="h-title">
        <p className="eyebrow main">Giả thuyết · cần thầy cô xác nhận</p>
        <h2 id="h-title" className="title-md">Lỗi sai đang theo dõi</h2>
        {!progress?.hypotheses.length && <p className="empty">Chưa có giả thuyết lỗi nào.</p>}
        {progress?.hypotheses.map(h => { const s = HYPOTHESIS[String(h.status)] || { label: String(h.status), tone: "" }; const skill = progress.skills.find(k => k.skill_id === h.skill_id); return <div className="hyp" key={`${h.skill_id}-${h.misconception_id}`}>
          <div className="split-head"><p className="mis-title">{String(h.title || h.misconception_id)}</p><span className={`badge ${s.tone}`}>{s.label}</span></div>
          <p className="eyebrow muted">{skill ? `${topicCode(`TOPIC-${skill.concept_id}`) || skill.concept_id} · ${skill.title}` : String(h.skill_id)}</p>
        </div>; })}
      </section>
    </div>

    <section className="t-block" aria-labelledby="s-title">
      <h2 id="s-title" className="title-lg sessions-title">Các phiên học</h2>
      {!sessions.length && <p className="empty">Học sinh chưa bắt đầu phiên học nào.</p>}
      {sessions.map((session, index) => { const st = sessionStatus(session.status); return <button type="button" key={session.session_id} className={session.session_id === openId ? "session-row selected" : "session-row"} onClick={() => openReport(session.session_id)}>
        <span className="session-day">{dayMonth(session.created_at)}</span>
        <span className="session-main"><span className="session-title">{skillTitle(session.topic_id) || `Phiên học ${sessions.length - index}`}</span><span>{[topicCode(session.topic_id), clock(session.created_at)].filter(Boolean).join(" · ")}</span></span>
        <span className={`status ${st.tone}`}>{st.label}</span>
        <span className="text-link">{session.status === "completed" ? "Báo cáo" : "Xem phiên"} →</span>
      </button>; })}
    </section>

    {openId && !report && !loadError && <p className="busy-note" role="status"><span className="pulse" aria-hidden="true" />Đang tải báo cáo phiên…</p>}
    {report && <div id="session-report" className="teacher-report"><LearningReport report={report} embedded startedAt={opened?.created_at} /></div>}
    {dialog}
  </TeacherShell>;
}
