"use client";
import { useState, type FormEvent, type RefObject } from "react";
import type { CreatedStudents, StudentCredentials } from "../lib/api-types";
import { api, ApiFailure } from "../lib/api";
import { Icon } from "./Icon";

const MAX_STUDENTS = 60;
const asText = (rows: StudentCredentials[]) => rows.map(r => `${r.display_name}\t${r.username}\t${r.temporary_password}`).join("\n");
const csvCell = (value: string) => `"${value.replaceAll('"', '""')}"`;

function downloadCsv(rows: StudentCredentials[]) {
  const lines = [["Họ tên", "Tên đăng nhập", "Mật khẩu tạm"], ...rows.map(r => [r.display_name, r.username, r.temporary_password])];
  const blob = new Blob(["﻿" + lines.map(line => line.map(csvCell).join(",")).join("\r\n")], { type: "text/csv;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `tai-khoan-hoc-sinh-${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  URL.revokeObjectURL(link.href);
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return <button type="button" className="link-button" onClick={async () => {
    await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500);
  }}>{copied ? "Đã sao chép" : label}</button>;
}

export function CredentialsTable({ rows }: { rows: StudentCredentials[] }) {
  return <>
    <div className="table-scroll"><table className="data-table credentials-table">
      <thead><tr><th scope="col">Họ tên</th><th scope="col">Tên đăng nhập</th><th scope="col">Mật khẩu tạm</th><th scope="col"><span className="sr-only">Sao chép</span></th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.account_id}><td>{row.display_name}</td><td><code>{row.username}</code></td><td><code>{row.temporary_password}</code></td>
        <td><CopyButton text={`Tên đăng nhập: ${row.username}\nMật khẩu tạm: ${row.temporary_password}`} label="Sao chép" /></td></tr>)}</tbody>
    </table></div>
    <div className="modal-actions">
      <CopyButton text={asText(rows)} label="Sao chép tất cả" />
      <button type="button" onClick={() => downloadCsv(rows)}>Tải file CSV</button>
    </div>
  </>;
}

export function AddStudentsDialog({ dialogRef, onCreated }: { dialogRef: RefObject<HTMLDialogElement | null>; onCreated: () => void }) {
  const [tab, setTab] = useState<"one" | "many">("one");
  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [usernameEdited, setUsernameEdited] = useState(false);
  const [list, setList] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<StudentCredentials[] | null>(null);
  const names = list.split(/\r?\n/).map(line => line.trim()).filter(Boolean);

  const reset = () => { setName(""); setUsername(""); setUsernameEdited(false); setList(""); setError(""); setCreated(null); };
  const suggest = async () => {
    if (!name.trim() || usernameEdited) return;
    try {
      const { usernames } = await api<{ usernames: string[] }>("teacher/username-suggestions", "POST", { display_names: [name.trim()] });
      setUsername(usernames[0]);
    } catch { /* The server generates one if left empty. */ }
  };
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const students = tab === "one" ? [{ display_name: name.trim(), username: username.trim() || null }] : names.map(display_name => ({ display_name }));
    setBusy(true); setError("");
    try {
      const result = await api<CreatedStudents>("teacher/students", "POST", { students });
      setCreated(result.created); onCreated();
    } catch (e) { setError((e as ApiFailure).message); } finally { setBusy(false); }
  };
  const tooMany = names.length > MAX_STUDENTS;

  return <dialog className="modal" ref={dialogRef} aria-labelledby="add-title" onClose={reset}>
    <div className="modal-head"><h2 id="add-title">{created ? "Đã tạo tài khoản" : "Thêm học sinh"}</h2>
      <button className="icon-button" aria-label="Đóng" onClick={() => dialogRef.current?.close()}><Icon name="close" /></button></div>
    {created ? <>
      <p>Đã tạo {created.length} tài khoản. Mật khẩu tạm <strong>chỉ hiện một lần</strong>: hãy sao chép hoặc tải file trước khi đóng. Học sinh sẽ phải đổi mật khẩu ở lần đăng nhập đầu tiên.</p>
      <CredentialsTable rows={created} />
      <div className="modal-actions"><button type="button" onClick={reset}>Thêm học sinh khác</button><button type="button" className="primary" onClick={() => dialogRef.current?.close()}>Xong</button></div>
    </> : <form onSubmit={submit} className="auth-form">
      <div className="tabs" role="tablist">
        <button type="button" role="tab" aria-selected={tab === "one"} onClick={() => setTab("one")}>Một học sinh</button>
        <button type="button" role="tab" aria-selected={tab === "many"} onClick={() => setTab("many")}>Cả danh sách</button>
      </div>
      {tab === "one" ? <>
        <label htmlFor="student-name">Họ tên</label>
        <input id="student-name" required maxLength={100} value={name} onChange={e => setName(e.target.value)} onBlur={suggest} placeholder="Nguyễn Văn An" />
        <label htmlFor="student-username">Tên đăng nhập</label>
        <input id="student-username" maxLength={40} autoCapitalize="none" spellCheck={false} aria-describedby="username-help" value={username}
          onChange={e => { setUsername(e.target.value.toLowerCase()); setUsernameEdited(true); }} placeholder="an.nguyen" />
        <small id="username-help" className="field-help">Tự gợi ý từ họ tên, có thể sửa. Chỉ gồm chữ thường không dấu, số, dấu chấm, gạch ngang.</small>
      </> : <>
        <label htmlFor="student-list">Danh sách họ tên, mỗi dòng một học sinh</label>
        <textarea id="student-list" rows={10} value={list} onChange={e => setList(e.target.value)} aria-describedby="list-help" placeholder={"Nguyễn Văn An\nTrần Thị Bình\nLê Minh Châu"} />
        <small id="list-help" className="field-help">Có thể dán cột họ tên từ Excel. Hệ thống tự tạo tên đăng nhập và mật khẩu tạm. {names.length} học sinh{tooMany ? `, tối đa ${MAX_STUDENTS} mỗi lần` : ""}.</small>
      </>}
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="modal-actions"><button type="button" onClick={() => dialogRef.current?.close()}>Hủy</button>
        <button className="primary" disabled={busy || (tab === "one" ? !name.trim() : !names.length || tooMany)}>{busy ? "Đang tạo…" : tab === "one" ? "Tạo tài khoản" : `Tạo ${names.length} tài khoản`}</button></div>
    </form>}
  </dialog>;
}
