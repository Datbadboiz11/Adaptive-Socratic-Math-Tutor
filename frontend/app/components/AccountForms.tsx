"use client";
import { useState, type FormEvent } from "react";
import type { AccountView } from "../lib/api-types";
import { api, ApiFailure } from "../lib/api";
import { homeFor } from "../lib/home";
import { BrandLogo } from "./BrandLogo";

export function AuthCard({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return <main className="auth-page">
    <section className="auth-card panel" aria-labelledby="auth-title">
      <BrandLogo />
      <h1 id="auth-title">{title}</h1>
      <p className="auth-description">{description}</p>
      {children}
    </section>
  </main>;
}

export function LoginForm() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const { account } = await api<{ account: AccountView }>("auth/login", "POST", { username, password });
      window.location.assign(homeFor(account));
    } catch (e) { setError((e as ApiFailure).message); setBusy(false); }
  };
  return <AuthCard title="Đăng nhập" description="Dùng tài khoản giáo viên cấp cho em, hoặc tài khoản giáo viên của trường.">
    <form className="auth-form" onSubmit={submit}>
      <label htmlFor="username">Tên đăng nhập</label>
      <input id="username" autoComplete="username" autoCapitalize="none" spellCheck={false} required maxLength={40}
        value={username} onChange={e => setUsername(e.target.value)} />
      <label htmlFor="password">Mật khẩu</label>
      <input id="password" type="password" autoComplete="current-password" required maxLength={128}
        value={password} onChange={e => setPassword(e.target.value)} />
      {error && <p className="form-error" role="alert">{error}</p>}
      <button className="primary" disabled={busy || !username || !password}>{busy ? "Đang đăng nhập…" : "Đăng nhập"}</button>
    </form>
    <p className="auth-footnote">Quên mật khẩu? Hãy nhờ giáo viên đặt lại mật khẩu cho em.</p>
  </AuthCard>;
}

export function ChangePasswordForm({ account }: { account: AccountView }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const first = account.must_change_password;
  const mismatch = repeat.length > 0 && next !== repeat;
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (next !== repeat) return;
    setBusy(true); setError("");
    try {
      const updated = await api<AccountView>("auth/password", "POST", { current_password: current, new_password: next });
      window.location.assign(homeFor(updated));
    } catch (e) { setError((e as ApiFailure).message); setBusy(false); }
  };
  return <AuthCard title={first ? "Đặt mật khẩu mới" : "Đổi mật khẩu"}
    description={first ? `Chào ${account.display_name}. Đây là lần đăng nhập đầu tiên, hãy đổi mật khẩu tạm thành mật khẩu của riêng mình.`
      : `Tài khoản ${account.username}. Các thiết bị khác đang đăng nhập sẽ phải đăng nhập lại.`}>
    <form className="auth-form" onSubmit={submit}>
      <label htmlFor="current">{first ? "Mật khẩu tạm" : "Mật khẩu hiện tại"}</label>
      <input id="current" type="password" autoComplete="current-password" required maxLength={128}
        value={current} onChange={e => setCurrent(e.target.value)} />
      <label htmlFor="new">Mật khẩu mới</label>
      <input id="new" type="password" autoComplete="new-password" required minLength={8} maxLength={128}
        aria-describedby="new-help" value={next} onChange={e => setNext(e.target.value)} />
      <small id="new-help" className="field-help">Ít nhất 8 ký tự.</small>
      <label htmlFor="repeat">Nhập lại mật khẩu mới</label>
      <input id="repeat" type="password" autoComplete="new-password" required maxLength={128}
        aria-invalid={mismatch} value={repeat} onChange={e => setRepeat(e.target.value)} />
      {mismatch && <p className="form-error">Hai lần nhập mật khẩu mới chưa khớp.</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
      <button className="primary" disabled={busy || next.length < 8 || next !== repeat || !current}>{busy ? "Đang lưu…" : "Lưu mật khẩu"}</button>
      {!first && <a className="auth-back" href={homeFor(account)}>Quay lại</a>}
    </form>
  </AuthCard>;
}

export function AccountMenu({ account }: { account: Pick<AccountView, "display_name" | "username"> }) {
  const [busy, setBusy] = useState(false);
  const logout = async () => {
    setBusy(true);
    try { await api("auth/logout", "POST"); } finally { window.location.assign("/login"); }
  };
  return <div className="account-menu">
    <span className="avatar" aria-hidden="true">{account.display_name.slice(0, 1).toLocaleUpperCase("vi")}</span>
    <div className="account-menu-text">
      <strong>{account.display_name}</strong>
      <span><a href="/account">Đổi mật khẩu</a> · <button type="button" className="link-button" disabled={busy} onClick={logout}>Đăng xuất</button></span>
    </div>
  </div>;
}
