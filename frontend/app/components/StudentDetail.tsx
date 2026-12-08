"use client";
import { useEffect, useState } from "react";
import type { AccountView, ProgressSummary, Report, StudentSession, TeacherStudent } from "../lib/api-types";
import { api, ApiFailure } from "../lib/api";
import { Icon } from "./Icon";
import { LearningReport } from "./LearningReport";
import { MasteryOverview } from "./MasteryOverview";
import { formatDate, studentStatus, TeacherShell } from "./TeacherDashboard";

const SESSION_STATUS: Record<string, string> = { active: "Đang học", paused: "Tạm dừng", completed: "Đã kết thúc" };
const HYPOTHESIS_STATUS: Record<string, string> = { suspected: "Nghi ngờ", supported: "Có bằng chứng", ruled_out: "Đã loại trừ" };

export function StudentDetail({ account, accountId }: { account: AccountView; accountId: string }) {
  const [student, setStudent] = useState<TeacherStudent | null>(null);
  const [progress, setProgress] = useState<ProgressSummary | null>(null);
  const [sessions, setSessions] = useState<StudentSession[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [openId, setOpenId] = useState("");
  const [error, setError] = useState("");
  const base = `teacher/students/${accountId}`;

  useEffect(() => {
    Promise.all([api<TeacherStudent[]>("teacher/students"), api<ProgressSummary>(`${base}/progress`), api<StudentSession[]>(`${base}/sessions`)])
      .then(([list, summary, rows]) => { setStudent(list.find(s => s.account_id === accountId) || null); setProgress(summary); setSessions(rows); })
      .catch(e => setError((e as ApiFailure).message));
  }, [accountId, base]);

  const openReport = async (sessionId: string) => {
    setOpenId(sessionId); setReport(null); setError("");
    try { setReport(await api<Report>(`${base}/sessions/${sessionId}/report`)); }
    catch (e) { setError((e as ApiFailure).message); }
  };
  const titles = Object.fromEntries((progress?.skills || []).map(s => [s.skill_id, `${s.concept_id} · ${s.title}`]));
  const status = student && studentStatus(student);

  return <TeacherShell account={account}>
    <a className="text-button back-link" href="/teacher"><Icon name="arrow" size={16} style={{ transform: "rotate(180deg)" }} />Về danh sách lớp</a>
    <div className="page-heading"><div><h1>{student?.display_name || "Học sinh"}</h1>
      <p>{student ? <>Tên đăng nhập <code>{student.username}</code> · Lần học gần nhất {formatDate(student.last_active_at)}</> : "Đang tải…"}</p></div>
      {status && <span className={`pill ${status.tone}`}>{status.label}</span>}</div>
    {error && <div className="alert" role="alert"><Icon name="info" /><div><strong>Chưa tải được dữ liệu</strong><p>{error}</p></div></div>}

    {progress && <div className="stat-grid five" aria-label="Tổng quan học tập">{([
      ["Phiên học", progress.session_count], ["Bài đã làm", progress.problems_attempted],
      ["Lần tự làm được ghi nhận", progress.independent_observations], ["Tự làm đúng", progress.independent_correct],
      ["Đúng sau gợi ý", progress.assisted_correct],
    ] as const).map(([label, value]) => <div className="stat" key={label}><span className="stat-label">{label}</span><strong>{value}</strong></div>)}</div>}

    {progress && <MasteryOverview mastery={progress.skills} skills={progress.skills} />}

    <div className="dashboard-columns teacher-columns">
      <section className="panel teacher-section" aria-labelledby="sessions-title">
        <div className="section-head"><h2 id="sessions-title">Các phiên học</h2><span className="pill neutral">{sessions.length} phiên</span></div>
        {!sessions.length ? <div className="empty-state compact"><p>Học sinh chưa bắt đầu phiên học nào.</p></div> :
        <div className="history">{sessions.map((session, index) => <button key={session.session_id} className={`history-row ${session.session_id === openId ? "selected" : ""}`} onClick={() => openReport(session.session_id)}>
          <span className="history-icon"><Icon name={session.status === "completed" ? "check" : "book"} /></span>
          <span className="history-title"><strong>Phiên học {sessions.length - index}</strong><time dateTime={session.created_at}>{formatDate(session.created_at)}</time></span>
          <span className="pill neutral">{SESSION_STATUS[session.status] || session.status}</span>
        </button>)}</div>}
      </section>
      <section className="panel teacher-section" aria-labelledby="hypotheses-title">
        <div className="section-head"><h2 id="hypotheses-title">Giả thuyết lỗi đang theo dõi</h2><Icon name="lightbulb" /></div>
        {!progress?.hypotheses.length ? <div className="empty-state compact"><p>Chưa có giả thuyết lỗi nào.</p></div> :
        <ul className="misconception-list">{progress.hypotheses.map(h => <li key={`${h.skill_id}-${h.misconception_id}`}>
          <span><strong>{String(h.title || h.misconception_id)}</strong><br /><small className="muted">{titles[String(h.skill_id)] || String(h.skill_id)}</small></span>
          <span className={`pill ${h.status === "supported" ? "warning" : "neutral"}`}>{HYPOTHESIS_STATUS[String(h.status)] || String(h.status)}</span></li>)}</ul>}
      </section>
    </div>

    {openId && !report && !error && <div className="busy-note" role="status"><span className="loading-dot" />Đang tải báo cáo phiên…</div>}
    {report && <LearningReport report={report} />}
  </TeacherShell>;
}
