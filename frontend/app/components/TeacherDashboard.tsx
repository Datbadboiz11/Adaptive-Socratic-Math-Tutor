"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { AccountView, ClassOverview, StudentCredentials, TeacherStudent } from "../lib/api-types";
import { api, ApiFailure } from "../lib/api";
import { lastActive, pad, percent, topicCode } from "../lib/format";
import { AccountMenu } from "./AccountForms";
import { AddStudentsDialog, CredentialsTable } from "./AddStudents";
import { BrandLogo } from "./BrandLogo";
import { Icon } from "./Icon";

export function studentStatus(student: Pick<TeacherStudent, "disabled" | "must_change_password" | "weak_skills" | "session_count">) {
  if (student.disabled) return { label: "■ Đã khóa", tone: "err" };
  if (student.must_change_password) return { label: "Chưa đăng nhập", tone: "muted" };
  if (student.weak_skills > 0) return { label: "▲ Cần chú ý", tone: "err" };
  if (!student.session_count) return { label: "Chưa học", tone: "muted" };
  return { label: "● Đang học", tone: "ink" };
}

export function MasteryCell({ value, width = 110, weakBelow }: { value: number | null; width?: number; weakBelow: number }) {
  return <div className="mastery-cell">
    <div className={value !== null && value < weakBelow ? "meter deep" : "meter"} style={{ width }} aria-hidden="true">{value !== null && <span style={{ width: `${value}%` }} />}</div>
    <span className={value === null ? "muted" : value < weakBelow ? "acc" : undefined}>{value === null ? "–" : `${value}%`}</span>
  </div>;
}

export function TeacherShell({ account, children }: { account: AccountView; children: React.ReactNode }) {
  return <div className="app-shell teacher">
    <a className="skip-link" href="#main-content">Đến nội dung chính</a>
    <header className="topbar soft"><div className="wide topbar-inner">
      <a href="/teacher" className="brand" aria-label="Mở, trang giáo viên"><BrandLogo /></a>
      <span className="role-tag">/ giáo viên</span>
      <nav className="nav teacher-nav" aria-label="Điều hướng giáo viên"><a href="/teacher" aria-current="page">Lớp học</a></nav>
      <div className="topbar-end teacher-end"><AccountMenu account={account} variant="outline" /></div>
    </div></header>
    <main className="page" id="main-content" tabIndex={-1}>{children}</main>
  </div>;
}

export function useStudentActions(refresh: () => Promise<void>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [credentials, setCredentials] = useState<StudentCredentials | null>(null);
  const resetRef = useRef<HTMLDialogElement>(null);
  const act = async (fn: () => Promise<void>) => {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError((e as ApiFailure).message); } finally { setBusy(false); }
  };
  const resetPassword = (student: Pick<TeacherStudent, "account_id" | "display_name">) => {
    if (!window.confirm(`Đặt lại mật khẩu cho ${student.display_name}? Mật khẩu cũ sẽ không dùng được nữa.`)) return;
    act(async () => {
      setCredentials(await api<StudentCredentials>(`teacher/students/${student.account_id}/reset-password`, "POST"));
      resetRef.current?.showModal();
      await refresh();
    });
  };
  const toggleDisabled = (student: Pick<TeacherStudent, "account_id" | "display_name" | "disabled">) => {
    const disabled = !student.disabled;
    if (disabled && !window.confirm(`Khóa tài khoản ${student.display_name}? Dữ liệu học tập vẫn được giữ.`)) return;
    act(async () => { await api(`teacher/students/${student.account_id}/status`, "POST", { disabled }); await refresh(); });
  };
  const dialog = <dialog className="modal" ref={resetRef} aria-labelledby="reset-title" onClose={() => setCredentials(null)}>
    <div className="modal-head"><div><p className="eyebrow main">Đặt lại mật khẩu</p><h2 id="reset-title">Mật khẩu tạm mới.</h2></div>
      <button type="button" className="icon-button" aria-label="Đóng" onClick={() => resetRef.current?.close()}><Icon name="close" /></button></div>
    <div className="modal-body">
      <div className="note-box" role="note"><span className="diamond" aria-hidden="true" /><p><b>Mật khẩu tạm chỉ hiện một lần.</b> Gửi thông tin này cho học sinh. Em sẽ phải đổi mật khẩu khi đăng nhập.</p></div>
      {credentials && <CredentialsTable rows={[credentials]} />}
      <div className="modal-foot"><button type="button" className="btn sm" onClick={() => resetRef.current?.close()}>Xong</button></div>
    </div>
  </dialog>;
  return { busy, error, resetPassword, toggleDisabled, dialog };
}

function RowMenu({ student, busy, onReset, onToggle }: { student: TeacherStudent; busy: boolean; onReset: () => void; onToggle: () => void }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (event: Event) => { if (event instanceof KeyboardEvent ? event.key === "Escape" : !ref.current?.contains(event.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", close); document.addEventListener("keydown", close);
    return () => { document.removeEventListener("pointerdown", close); document.removeEventListener("keydown", close); };
  }, [open]);
  return <div className="account row-menu" ref={ref}>
    <button type="button" className="icon-button" aria-label={`Thao tác cho ${student.display_name}`} aria-expanded={open} aria-haspopup="true" onClick={() => setOpen(o => !o)}><Icon name="more" /></button>
    {open && <div className="menu-pop">
      <a href={`/teacher/students/${student.account_id}`}>Xem chi tiết</a>
      <button type="button" disabled={busy} onClick={() => { setOpen(false); onReset(); }}>Đặt lại mật khẩu</button>
      <button type="button" className={student.disabled ? undefined : "danger"} disabled={busy} onClick={() => { setOpen(false); onToggle(); }}>{student.disabled ? "Mở khóa tài khoản" : "Khóa tài khoản"}</button>
    </div>}
  </div>;
}

export function TeacherDashboard({ account }: { account: AccountView }) {
  const [students, setStudents] = useState<TeacherStudent[]>([]);
  const [overview, setOverview] = useState<ClassOverview | null>(null);
  const [loadError, setLoadError] = useState("");
  const [search, setSearch] = useState("");
  const addRef = useRef<HTMLDialogElement>(null);
  const refresh = useCallback(async () => {
    try {
      const [list, summary] = await Promise.all([api<TeacherStudent[]>("teacher/students"), api<ClassOverview>("teacher/overview")]);
      setStudents(list); setOverview(summary); setLoadError("");
    } catch (e) { setLoadError((e as ApiFailure).message); }
  }, []);
  useEffect(() => { refresh(); }, [refresh]);
  const { busy, error, resetPassword, toggleDisabled, dialog } = useStudentActions(refresh);

  const query = search.trim().toLocaleLowerCase("vi");
  const visible = useMemo(() => students.filter(s => !query || s.display_name.toLocaleLowerCase("vi").includes(query) || s.username.includes(query)), [students, query]);
  const threshold = percent(overview?.weak_threshold) ?? 50;
  const weakSkills = overview?.skills.filter(skill => skill.students_weak > 0) || [];
  const message = error || loadError;

  return <TeacherShell account={account}>
    <div className="page-head">
      <div><p className="eyebrow">Lớp học / {pad(students.length)} học sinh</p><h1 className="display">Lớp của {account.display_name}.</h1></div>
      <button type="button" className="btn" onClick={() => addRef.current?.showModal()}>Thêm học sinh<Icon name="plus" /></button>
    </div>
    {message && <div className="messages teacher-messages"><div className="alert" role="alert"><Icon name="info" /><div><strong>Chưa thể hoàn tất thao tác</strong><p>{message}</p></div></div></div>}

    <section className="stats ruled" aria-label="Số liệu lớp">
      <div className="stat"><p className="num">01</p><p className="v">{overview ? pad(overview.student_count) : "–"}</p><p className="l">Học sinh trong lớp</p></div>
      <div className="stat"><p className="num">02</p><p className="v">{overview ? <>{pad(overview.active_last_7_days)}<small>/{pad(overview.student_count)}</small></> : "–"}</p><p className="l">Học trong 7 ngày qua</p></div>
      <div className={weakSkills.length ? "stat highlight" : "stat"}><p className="num">03</p><p className="v">{pad(weakSkills.length)}</p><p className="l">Kỹ năng cả lớp cần ôn</p></div>
      <div className="stat"><p className="num">04</p><p className="v">{pad(overview?.misconceptions.length ?? 0)}</p><p className="l">Lỗi sai lặp lại</p></div>
    </section>

    <section className="t-block" aria-labelledby="students-title">
      <div className="split-head students-head">
        <h2 id="students-title" className="title-lg">Học sinh</h2>
        <label className="search"><Icon name="search" /><span className="sr-only">Tìm học sinh</span><input type="search" value={search} onChange={e => setSearch(e.target.value)} placeholder="Tên hoặc tên đăng nhập" /></label>
      </div>
      {!students.length ? <p className="empty"><strong>Lớp chưa có học sinh</strong>Bấm “Thêm học sinh” để tạo tài khoản cho từng em hoặc cả danh sách lớp.</p> :
      <div className="table-scroll"><table className="data-table students">
        <thead><tr><th scope="col">Học sinh</th><th scope="col">Trạng thái</th><th scope="col">Học gần nhất</th><th scope="col">Nắm vững tb</th><th scope="col">Cần ôn</th><th scope="col"><span className="sr-only">Thao tác</span></th></tr></thead>
        <tbody>{visible.map(student => { const status = studentStatus(student); return <tr key={student.account_id}>
          <td><a className="student-link" href={`/teacher/students/${student.account_id}`}><b>{student.display_name}</b><span>{student.username} · {student.session_count} phiên</span></a></td>
          <td className={`status ${status.tone}`}>{status.label}</td>
          <td className="cell-strong">{lastActive(student.last_active_at)}</td>
          <td><MasteryCell value={percent(student.mean_mastery)} weakBelow={threshold} /></td>
          <td className="cell-strong">{student.weak_skills ? pad(student.weak_skills) : "–"}</td>
          <td className="cell-end"><RowMenu student={student} busy={busy} onReset={() => resetPassword(student)} onToggle={() => toggleDisabled(student)} /></td>
        </tr>; })}</tbody>
      </table></div>}
      {!!students.length && !visible.length && <p className="empty">Không có học sinh khớp “{search}”.</p>}
    </section>

    <div className="pair">
      <section className="pair-main" aria-labelledby="class-skills">
        <h2 id="class-skills" className="title-md">Kỹ năng của cả lớp</h2>
        <p className="pair-lede">Chỉ tính học sinh đã tự làm ít nhất 3 lần. “Cần ôn” là mức nắm vững dưới {threshold}%.</p>
        {!overview?.skills.length && <p className="empty">Chưa có dữ liệu. Kỹ năng sẽ hiện ở đây khi học sinh bắt đầu làm bài.</p>}
        {overview?.skills.map(skill => { const value = percent(skill.mean_mastery); return <div className="skill-line" key={skill.skill_id}>
          <span className="num">{topicCode(`TOPIC-${skill.concept_id}`) || skill.concept_id}</span>
          <span className="skill-line-title">{skill.title}</span>
          <div className={skill.students_weak ? "meter deep" : "meter"} aria-hidden="true">{value !== null && <span style={{ width: `${value}%` }} />}</div>
          <span className={`skill-line-state ${value === null ? "muted" : skill.students_weak ? "acc" : ""}`}>{value === null ? "Chưa đủ dữ liệu" : `${value}% · ${skill.students_weak ? `${skill.students_weak} em cần ôn` : "Ổn"}`}</span>
        </div>; })}
      </section>
      <section className="pair-side" aria-labelledby="errors-title">
        <p className="eyebrow main">Giả thuyết hệ thống</p>
        <h2 id="errors-title" className="title-md">Lỗi sai lặp lại</h2>
        {!overview?.misconceptions.length && <p className="empty">Chưa ghi nhận lỗi sai lặp lại nào.</p>}
        {overview?.misconceptions.map(item => { const skill = overview.skills.find(s => s.skill_id === item.skill_id); return <div className="mis-row" key={`${item.skill_id}-${item.misconception_id}`}>
          <span className="mis-count" aria-label={`${item.students} học sinh`}>{item.students}</span>
          <div><p className="mis-title">{item.title}</p><p className="eyebrow muted">{skill ? `${topicCode(`TOPIC-${skill.concept_id}`) || skill.concept_id} · ${skill.title}` : `${item.students} học sinh`}</p></div>
        </div>; })}
      </section>
    </div>

    <AddStudentsDialog dialogRef={addRef} teacherName={account.display_name} onCreated={refresh} />
    {dialog}
  </TeacherShell>;
}
