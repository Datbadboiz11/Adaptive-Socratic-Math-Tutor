"use client";
import { useState, type FormEvent, type RefObject } from "react";
import type { CreatedStudents, StudentCredentials } from "../lib/api-types";
import { api, ApiFailure } from "../lib/api";
import { pad } from "../lib/format";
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

function CopyButton({ text, label, ariaLabel, className = "btn xs outline" }: { text: string; label: string; ariaLabel?: string; className?: string }) {
  const [copied, setCopied] = useState(false);
  return <button type="button" className={className} aria-label={ariaLabel} onClick={async () => {
    await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500);
  }}>{copied ? "Đã sao chép" : label}</button>;
}

export function CredentialsTable({ rows }: { rows: StudentCredentials[] }) {
  return <>
    <div className="table-scroll"><table className="data-table credentials">
      <thead><tr><th scope="col">Họ tên</th><th scope="col">Tên đăng nhập</th><th scope="col">Mật khẩu tạm</th><th scope="col"><span className="sr-only">Sao chép</span></th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.account_id}><td className="cell-strong">{row.display_name}</td><td className="mono">{row.username}</td><td className="mono pass">{row.temporary_password}</td>
        <td className="cell-end"><CopyButton text={`Tên đăng nhập: ${row.username}\nMật khẩu tạm: ${row.temporary_password}`} label="Sao chép" ariaLabel={`Sao chép tài khoản của ${row.display_name}`} /></td></tr>)}</tbody>
    </table></div>
    <div className="cred-actions">
      <CopyButton text={asText(rows)} label="Sao chép tất cả" className="btn sm outline" />
      <button type="button" className="btn sm outline" onClick={() => downloadCsv(rows)}>Tải file CSV ↓</button>
    </div>
  </>;
}

export function AddStudentsDialog({ dialogRef, teacherName, onCreated }: { dialogRef: RefObject<HTMLDialogElement | null>; teacherName: string; onCreated: () => void }) {
  const [tab, setTab] = useState<"one" | "many">("one");
  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [usernameEdited, setUsernameEdited] = useState(false);
  const [list, setList] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<StudentCredentials[] | null>(null);
  const names = list.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  const close = () => dialogRef.current?.close();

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
    <div className="modal-head">
      <div><p className="eyebrow main">Lớp của {teacherName} / {created ? "02" : "01"} / 02</p>
        <h2 id="add-title">{created ? `Đã tạo ${pad(created.length)} tài khoản.` : "Thêm học sinh."}</h2></div>
      <button type="button" className="icon-button" aria-label="Đóng" onClick={close}><Icon name="close" /></button>
    </div>
    <div className="modal-body">
      {created ? <>
        <div className="note-box" role="note"><span className="diamond" aria-hidden="true" /><p><b>Mật khẩu tạm chỉ hiện một lần.</b> Hãy sao chép hoặc tải file trước khi đóng. Các em sẽ đổi mật khẩu ở lần đăng nhập đầu tiên.</p></div>
        <CredentialsTable rows={created} />
        <div className="modal-foot"><button type="button" className="text-link" onClick={reset}>Thêm em khác</button><button type="button" className="btn sm" onClick={close}>Xong</button></div>
      </> : <form onSubmit={submit}>
        <div className="tabs" role="tablist" aria-label="Cách thêm">
          <button type="button" role="tab" aria-selected={tab === "one"} onClick={() => setTab("one")}>01 · Một học sinh</button>
          <button type="button" role="tab" aria-selected={tab === "many"} onClick={() => setTab("many")}>02 · Cả danh sách</button>
        </div>
        {tab === "one" ? <div className="add-fields">
          <label className="field-label" htmlFor="student-name">Họ tên</label>
          <input id="student-name" className="input" required maxLength={100} value={name} onChange={e => setName(e.target.value)} onBlur={suggest} placeholder="Nguyễn Văn An" />
          <label className="field-label spaced" htmlFor="student-username">Tên đăng nhập</label>
          <input id="student-username" className="input mono" maxLength={40} autoCapitalize="none" spellCheck={false} aria-describedby="username-help" value={username}
            onChange={e => { setUsername(e.target.value.toLowerCase()); setUsernameEdited(true); }} placeholder="an.nguyen" />
          <p id="username-help" className="field-help">Gợi ý từ họ tên, thầy cô có thể sửa. Chỉ gồm chữ thường không dấu, số, dấu chấm, gạch ngang.</p>
        </div> : <div className="add-fields">
          <label className="field-label" htmlFor="student-list">Họ tên học sinh, mỗi dòng một em</label>
          <textarea id="student-list" className="names lined" rows={6} value={list} onChange={e => setList(e.target.value)} aria-describedby="list-help" placeholder={"Nguyễn Văn An\nTrần Thị Bình\nLê Minh Châu"} />
          <p id="list-help" className="field-help">Có thể dán thẳng cột họ tên từ Excel. Tối đa {MAX_STUDENTS} em một lần. Tên đăng nhập được tạo tự động.{tooMany && <b className="over"> Danh sách đang có {names.length} em.</b>}</p>
        </div>}
        {error && <p className="field-error" role="alert">{error}</p>}
        <div className="modal-foot"><button type="button" className="text-link" onClick={close}>Hủy</button>
          <button className="btn" disabled={busy || (tab === "one" ? !name.trim() : !names.length || tooMany)}>{busy ? "Đang tạo…" : tab === "one" ? "Tạo tài khoản" : `Tạo ${pad(names.length)} tài khoản`}<span aria-hidden="true">→</span></button></div>
      </form>}
    </div>
  </dialog>;
}
