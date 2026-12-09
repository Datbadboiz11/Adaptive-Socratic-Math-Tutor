"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import type { AccountView } from "../lib/api-types";
import { api, ApiFailure } from "../lib/api";
import { homeFor } from "../lib/home";
import { BrandLogo } from "./BrandLogo";
import { Icon } from "./Icon";

export async function logout() {
  try { await api("auth/logout", "POST"); } finally { window.location.assign("/login"); }
}

export function LoginForm() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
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
  return <div className="login">
    <section className="login-intro" aria-label="Giới thiệu">
      <BrandLogo />
      <div>
        <p className="login-title">Học toán<br />từ cách nghĩ.</p>
        <p className="login-lede">Gia sư không đưa đáp án. Gia sư hỏi đúng câu để em tự tìm ra lời giải.</p>
      </div>
      <img className="login-art" src="/illustrations/hero.svg" width={720} height={640} alt="Mặt cầu dạng lưới và đồ thị parabol y = x² − 4x + 3 với đỉnh (2, −1)" />
    </section>
    <main className="login-main" id="main-content">
      <form className="login-form" onSubmit={submit}>
        <p className="eyebrow main">01 / Đăng nhập</p>
        <h1 className="login-h1">Vào lớp.</h1>
        <p className="lede login-help">Học sinh dùng tài khoản thầy cô đã phát. Giáo viên dùng tài khoản của trường.</p>
        <label className="field-label" htmlFor="username">Tên đăng nhập</label>
        <input id="username" className="input mono" autoComplete="username" autoCapitalize="none" spellCheck={false} required maxLength={40}
          placeholder="ví dụ: minhanh" value={username} onChange={e => setUsername(e.target.value)} />
        <label className="field-label spaced" htmlFor="password">Mật khẩu</label>
        <div className="password-field">
          <input id="password" type={visible ? "text" : "password"} autoComplete="current-password" required maxLength={128}
            value={password} onChange={e => setPassword(e.target.value)} />
          <button type="button" aria-label={visible ? "Ẩn mật khẩu" : "Hiện mật khẩu"} aria-pressed={visible} onClick={() => setVisible(v => !v)}><Icon name="eye" /></button>
        </div>
        {error && <p className="field-error" role="alert">{error}</p>}
        <button className="btn block login-submit" disabled={busy}>{busy ? "Đang đăng nhập…" : "Đăng nhập"}<span aria-hidden="true">→</span></button>
        <div className="login-note"><span className="diamond small" aria-hidden="true" /><p>Quên mật khẩu? Nhờ thầy cô đặt lại, em sẽ nhận một mật khẩu tạm mới.</p></div>
      </form>
    </main>
  </div>;
}

export function ChangePasswordForm({ account }: { account: AccountView }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const first = account.must_change_password;
  const student = account.role === "student";
  const longEnough = next.length >= 8;
  const matches = repeat.length > 0 && next === repeat;
  const mismatch = repeat.length > 0 && next !== repeat;
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!longEnough || !matches) return;
    setBusy(true); setError("");
    try {
      const updated = await api<AccountView>("auth/password", "POST", { current_password: current, new_password: next });
      window.location.assign(homeFor(updated));
    } catch (e) { setError((e as ApiFailure).message); setBusy(false); }
  };
  const rule = (ok: boolean, bad: boolean, okText: string, waitText: string, badText: string) =>
    <span className={ok ? "rule-state ok" : bad ? "rule-state bad" : "rule-state"}>{ok ? `■ ${okText}` : bad ? `□ ${badText}` : `□ ${waitText}`}</span>;
  return <div className="account-page">
    <header className="topbar soft"><div className="wide topbar-inner">
      {first ? <BrandLogo /> : <a className="brand" href={homeFor(account)} aria-label="Mở, quay lại"><BrandLogo /></a>}
      <div className="topbar-end">
        {!first && <a className="text-link" href={homeFor(account)}>Quay lại</a>}
        <button type="button" className="text-link" onClick={logout}>Đăng xuất</button>
      </div>
    </div></header>
    <main className="page account-main" id="main-content">
      <div className="account-copy">
        <p className="eyebrow main">{first ? "Lần đăng nhập đầu tiên" : `Tài khoản / ${account.username}`}</p>
        <h1 className="hero-title">Chào {account.display_name}.<br /><span className="accent">{first ? `Đặt mật khẩu của riêng ${student ? "em" : "mình"}.` : "Đổi mật khẩu."}</span></h1>
        <p className="lede account-lede">{first
          ? `Mật khẩu tạm ${student ? "thầy cô phát" : "được cấp"} chỉ dùng một lần. Đừng chia sẻ mật khẩu mới với ${student ? "bạn bè" : "người khác"}.`
          : "Các thiết bị khác đang đăng nhập sẽ phải đăng nhập lại."}</p>
        <ol id="rules" className="rules">
          <li><span><span className="rule-n">01</span>Ít nhất 8 ký tự</span>{rule(longEnough, false, "Đạt", "Chưa đạt", "")}</li>
          <li><span><span className="rule-n">02</span>Hai lần nhập giống nhau</span>{rule(matches, mismatch, "Khớp", "Chưa nhập", "Chưa khớp")}</li>
        </ol>
      </div>
      <form className="account-form" onSubmit={submit}>
        <label className="field-label" htmlFor="current">{first ? "Mật khẩu tạm" : "Mật khẩu hiện tại"}</label>
        <input id="current" className="input" type="password" autoComplete="current-password" required maxLength={128} value={current} onChange={e => setCurrent(e.target.value)} />
        <label className="field-label spaced" htmlFor="new">Mật khẩu mới</label>
        <input id="new" className="input" type="password" autoComplete="new-password" required minLength={8} maxLength={128} aria-describedby="rules" value={next} onChange={e => setNext(e.target.value)} />
        <label className="field-label spaced" htmlFor="repeat">Nhập lại mật khẩu mới</label>
        <input id="repeat" className="input" type="password" autoComplete="new-password" required maxLength={128} aria-invalid={mismatch}
          aria-describedby={mismatch ? "repeat-error" : undefined} value={repeat} onChange={e => setRepeat(e.target.value)} />
        {mismatch && <p id="repeat-error" className="field-error">← Chưa giống mật khẩu mới</p>}
        {error && <p className="field-error" role="alert">{error}</p>}
        <button className="btn block account-submit" disabled={busy || !longEnough || !matches || !current}>{busy ? "Đang lưu…" : "Lưu mật khẩu"}<span aria-hidden="true">→</span></button>
      </form>
    </main>
  </div>;
}

export function AccountMenu({ account, variant = "solid" }: { account: Pick<AccountView, "display_name" | "username">; variant?: "solid" | "outline" }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (event: Event) => { if (event instanceof KeyboardEvent ? event.key === "Escape" : !ref.current?.contains(event.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => { document.removeEventListener("pointerdown", close); document.removeEventListener("keydown", close); };
  }, [open]);
  return <div className="account" ref={ref}>
    <button type="button" className={variant === "outline" ? "account-button outline" : "account-button"} aria-expanded={open} aria-haspopup="true"
      aria-label={`Tài khoản của ${account.display_name}`} onClick={() => setOpen(o => !o)}>{account.display_name}<Icon name="chevron" /></button>
    {open && <div className="menu-pop">
      <p><strong>{account.display_name}</strong>{account.username}</p>
      <a href="/account">Đổi mật khẩu</a>
      <button type="button" disabled={busy} onClick={() => { setBusy(true); logout(); }}>Đăng xuất</button>
    </div>}
  </div>;
}
