"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { AccountView, ClassOverview, StudentCredentials, TeacherStudent } from "../lib/api-types";
import { api, ApiFailure } from "../lib/api";
import { AccountMenu } from "./AccountForms";
import { AddStudentsDialog, CredentialsTable } from "./AddStudents";
import { BrandLogo } from "./BrandLogo";
import { Icon } from "./Icon";

export const formatDate = (value: string | null | undefined) => value
  ? new Date(value).toLocaleString("vi-VN", { timeZone: "Asia/Bangkok", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" })
  : "Chưa học";
export const percent = (value: number | null | undefined) => value === null || value === undefined ? "–" : `${Math.round(value * 100)}%`;

export function studentStatus(student: Pick<TeacherStudent, "disabled" | "must_change_password">) {
  if (student.disabled) return { label: "Đã khóa", tone: "warning" };
  if (student.must_change_password) return { label: "Chưa đăng nhập lần đầu", tone: "neutral" };
  return { label: "Đang hoạt động", tone: "success" };
}

export function TeacherShell({ account, children }: { account: AccountView; children: React.ReactNode }) {
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Đến nội dung chính</a>
    <header className="topbar"><div className="topbar-inner">
      <a href="/teacher" className="brand" aria-label="Mở, lớp học"><BrandLogo /></a>
      <span className="role-label">Trang giáo viên</span>
      <AccountMenu account={account} />
    </div></header>
    <main className="workspace" id="main-content" tabIndex={-1}>{children}</main>
  </div>;
}

export function TeacherDashboard({ account }: { account: AccountView }) {
  const [students, setStudents] = useState<TeacherStudent[]>([]);
  const [overview, setOverview] = useState<ClassOverview | null>(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const [credentials, setCredentials] = useState<StudentCredentials | null>(null);
  const addRef = useRef<HTMLDialogElement>(null);
  const resetRef = useRef<HTMLDialogElement>(null);

  const refresh = useCallback(async () => {
    try {
      const [list, summary] = await Promise.all([api<TeacherStudent[]>("teacher/students"), api<ClassOverview>("teacher/overview")]);
      setStudents(list); setOverview(summary); setError("");
    } catch (e) { setError((e as ApiFailure).message); }
  }, []);
  useEffect(() => { refresh(); }, [refresh]);

  const act = async (fn: () => Promise<void>) => {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError((e as ApiFailure).message); } finally { setBusy(false); }
  };
  const resetPassword = (student: TeacherStudent) => {
    if (!window.confirm(`Đặt lại mật khẩu cho ${student.display_name}? Mật khẩu cũ sẽ không dùng được nữa.`)) return;
    act(async () => {
      setCredentials(await api<StudentCredentials>(`teacher/students/${student.account_id}/reset-password`, "POST"));
      resetRef.current?.showModal();
      await refresh();
    });
  };
  const toggleDisabled = (student: TeacherStudent) => {
    const disabled = !student.disabled;
    if (disabled && !window.confirm(`Khóa tài khoản ${student.display_name}? Dữ liệu học tập vẫn được giữ.`)) return;
    act(async () => { await api(`teacher/students/${student.account_id}/status`, "POST", { disabled }); await refresh(); });
  };

  const query = search.trim().toLocaleLowerCase("vi");
  const visible = useMemo(() => students.filter(s => !query || s.display_name.toLocaleLowerCase("vi").includes(query) || s.username.includes(query)), [students, query]);
  const weakSkills = overview?.skills.filter(skill => skill.students_weak > 0) || [];

  return <TeacherShell account={account}>
    <div className="page-heading"><div><h1>Lớp của {account.display_name}</h1><p>Theo dõi tiến độ của từng học sinh và những kỹ năng cả lớp còn yếu.</p></div>
      <button className="primary" onClick={() => addRef.current?.showModal()}><Icon name="plus" size={18} />Thêm học sinh</button></div>
    {error && <div className="alert" role="alert"><Icon name="info" /><div><strong>Chưa thể hoàn tất thao tác</strong><p>{error}</p></div></div>}

    <div className="stat-grid" aria-label="Tổng quan lớp">{([
      ["overview", overview?.student_count ?? "–", "Học sinh trong lớp", "Tài khoản do bạn quản lý"],
      ["clock", overview?.active_last_7_days ?? "–", "Học trong 7 ngày qua", "Có ít nhất một phiên học"],
      ["target", weakSkills.length, "Kỹ năng cần chú ý", `Có học sinh dưới ${percent(overview?.weak_threshold)}`],
    ] as const).map(([icon, value, label, detail]) => <div className="stat" key={label}><span className="stat-label">{label}</span><span className="stat-icon"><Icon name={icon} /></span><strong>{value}</strong><small>{detail}</small></div>)}</div>

    <section className="panel teacher-section" aria-labelledby="students-title">
      <div className="section-head"><h2 id="students-title">Học sinh</h2>
        <label className="search-field"><Icon name="search" /><span className="sr-only">Tìm học sinh</span><input type="search" value={search} onChange={e => setSearch(e.target.value)} placeholder="Tìm theo tên…" /></label></div>
      {!students.length ? <div className="empty-state compact"><h3>Lớp chưa có học sinh</h3><p>Bấm “Thêm học sinh” để tạo tài khoản cho từng em hoặc cả danh sách lớp.</p></div> :
      <div className="table-scroll"><table className="data-table">
        <thead><tr><th scope="col">Học sinh</th><th scope="col">Trạng thái</th><th scope="col">Số phiên</th><th scope="col">Lần học gần nhất</th><th scope="col">Kỹ năng đã ước lượng</th><th scope="col">Cần ôn</th><th scope="col">Nắm vững TB</th><th scope="col"><span className="sr-only">Thao tác</span></th></tr></thead>
        <tbody>{visible.map(student => { const status = studentStatus(student); return <tr key={student.account_id}>
          <td><a href={`/teacher/students/${student.account_id}`}><strong>{student.display_name}</strong></a><br /><small className="muted">{student.username}</small></td>
          <td><span className={`pill ${status.tone}`}>{status.label}</span></td>
          <td>{student.session_count}</td>
          <td>{formatDate(student.last_active_at)}</td>
          <td>{student.estimated_skills}</td>
          <td>{student.weak_skills ? <span className="pill warning">{student.weak_skills}</span> : 0}</td>
          <td>{percent(student.mean_mastery)}</td>
          <td className="row-actions"><button className="link-button" disabled={busy} onClick={() => resetPassword(student)}>Đặt lại mật khẩu</button>
            <button className="link-button" disabled={busy} onClick={() => toggleDisabled(student)}>{student.disabled ? "Mở khóa" : "Khóa"}</button></td>
        </tr>; })}</tbody>
      </table></div>}
      {!!students.length && !visible.length && <p className="muted">Không có học sinh khớp “{search}”.</p>}
    </section>

    <div className="dashboard-columns teacher-columns">
      <section className="panel teacher-section" aria-labelledby="skills-title">
        <div className="section-head"><h2 id="skills-title">Kỹ năng của cả lớp</h2><Icon name="chart" /></div>
        <p className="section-description">Chỉ tính học sinh đã có ít nhất 3 lần tự làm của kỹ năng. “Cần ôn” là ước lượng nắm vững dưới {percent(overview?.weak_threshold)}.</p>
        {!overview?.skills.length ? <div className="empty-state compact"><p>Chưa có dữ liệu. Kỹ năng sẽ hiện ở đây khi học sinh bắt đầu làm bài.</p></div> :
        <div className="table-scroll"><table className="data-table">
          <thead><tr><th scope="col">Kỹ năng</th><th scope="col">Đã ước lượng</th><th scope="col">Cần ôn</th><th scope="col">Nắm vững TB</th></tr></thead>
          <tbody>{overview.skills.map(skill => <tr key={skill.skill_id}><td><strong>{skill.concept_id}</strong> · {skill.title}</td><td>{skill.students_estimated}</td>
            <td>{skill.students_weak ? <span className="pill warning">{skill.students_weak}</span> : 0}</td><td>{percent(skill.mean_mastery)}</td></tr>)}</tbody>
        </table></div>}
      </section>
      <section className="panel teacher-section" aria-labelledby="errors-title">
        <div className="section-head"><h2 id="errors-title">Lỗi sai thường gặp</h2><Icon name="lightbulb" /></div>
        <p className="section-description">Giả thuyết lỗi hệ thống đang theo dõi, đếm theo số học sinh.</p>
        {!overview?.misconceptions.length ? <div className="empty-state compact"><p>Chưa ghi nhận lỗi sai lặp lại nào.</p></div> :
        <ul className="misconception-list">{overview.misconceptions.map(item => <li key={`${item.skill_id}-${item.misconception_id}`}>
          <span>{item.title}</span><span className="pill neutral">{item.students} học sinh</span></li>)}</ul>}
      </section>
    </div>

    <AddStudentsDialog dialogRef={addRef} onCreated={refresh} />
    <dialog className="modal" ref={resetRef} aria-labelledby="reset-title" onClose={() => setCredentials(null)}>
      <div className="modal-head"><h2 id="reset-title">Mật khẩu tạm mới</h2><button className="icon-button" aria-label="Đóng" onClick={() => resetRef.current?.close()}><Icon name="close" /></button></div>
      <p>Gửi thông tin này cho học sinh. Mật khẩu tạm chỉ hiện một lần; học sinh sẽ phải đổi mật khẩu khi đăng nhập.</p>
      {credentials && <CredentialsTable rows={[credentials]} />}
    </dialog>
  </TeacherShell>;
}
