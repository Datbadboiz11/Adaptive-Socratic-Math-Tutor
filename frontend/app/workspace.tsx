"use client";
import { useEffect, useRef, useState } from "react";
import type { AccountView, SessionView } from "./lib/api-types";
import { api } from "./lib/api";
import { useTutorSession } from "./hooks/useTutorSession";
import { clock, dayMonth, findTopic, gradeText, sessionStatus, sessionTopicId } from "./lib/format";
import { LearningReport } from "./components/LearningReport";
import { LearnSession, sessionCrumb, type SessionAction } from "./components/LearnSession";
import { entryTitle, HistoryView, Overview, ProgressView, type HistoryEntry } from "./components/StudentViews";
import { groupByGrade, TopicCatalogue } from "./components/TopicCatalogue";
import { BrandLogo, SiteFooter } from "./components/BrandLogo";
import { AccountMenu, logout } from "./components/AccountForms";
import { Icon } from "./components/Icon";

type View = "overview" | "learn" | "topics" | "history" | "progress" | "report";
const navigation: { id: View; title: string }[] = [
  { id: "overview", title: "Tổng quan" }, { id: "learn", title: "Học" }, { id: "topics", title: "Chủ đề" },
  { id: "history", title: "Lịch sử" }, { id: "progress", title: "Tiến độ" },
];
const views: View[] = [...navigation.map(n => n.id), "report"];

export default function Workspace({ initialReady, account }: { initialReady: boolean; account: AccountView }) {
  const { topics, selectedTopic, setSelectedTopic, selectedTopicData, profile, history,
    session, draft, setDraft, report, progressSummary, busy, thinking, error, notice, conflict, pending, ready, dirty, locked,
    feedbackRef, retry, reconnect, reconcile, startSession, openSession, submitTurn, saveThen, saveDraft, resume,
  } = useTutorSession(initialReady);
  const [view, setView] = useState<View>("overview");
  const [preview, setPreview] = useState<SessionView | null>(null);
  const mainRef = useRef<HTMLElement>(null);
  const drawerRef = useRef<HTMLDialogElement>(null);
  const previousView = useRef<View>(view);

  useEffect(() => {
    const sync = () => {
      const next = window.location.hash.slice(1) as View;
      if (views.includes(next)) setView(next);
      else if (!next) setView("overview");
    };
    sync();
    window.addEventListener("hashchange", sync);
    const media = window.matchMedia("(min-width: 1081px)");
    const close = () => { if (media.matches) drawerRef.current?.close(); };
    media.addEventListener("change", close);
    return () => { window.removeEventListener("hashchange", sync); media.removeEventListener("change", close); };
  }, []);
  useEffect(() => {
    if (previousView.current === view) return;
    previousView.current = view;
    mainRef.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [view]);
  const openId = history.find(entry => entry.status !== "completed")?.session_id;
  const hasSession = Boolean(session);
  useEffect(() => {
    if (hasSession || !openId) return;
    let current = true;
    api<SessionView>(`sessions/${openId}`).then(value => { if (current) setPreview(value); }).catch(() => {});
    return () => { current = false; };
  }, [hasSession, openId]);

  const navigate = (next: View) => {
    drawerRef.current?.close();
    if (next === view) requestAnimationFrame(() => mainRef.current?.focus());
    setView(next);
    window.location.hash = next;
  };
  const openEntry = async (entry: HistoryEntry) => { await openSession(entry.session_id); navigate(entry.status === "completed" ? "report" : "learn"); };
  const chooseTopic = (topicId: string) => { setSelectedTopic(topicId); navigate("learn"); };
  const startLearning = async () => { await startSession(); navigate("learn"); };
  const live = session && session.status !== "completed" ? session : null;
  const resumable = live || (preview && preview.status !== "completed" && !session ? preview : null);
  const resumeLearning = () => { if (live) navigate("learn"); else if (resumable) openEntry({ session_id: resumable.session_id, status: resumable.status, created_at: resumable.created_at }); else navigate("topics"); };
  const sessionTopic = session ? findTopic(topics, sessionTopicId(session)) : undefined;
  const title = session ? sessionTopic?.title || ("equation" in session.problem ? "Phương trình bậc nhất" : `Bài luyện ${session.problem.concept_id}`) : "";
  const inSession = view === "learn" && Boolean(live) && !report;
  const latestDone = history.find(entry => entry.status === "completed");
  const act = (action: SessionAction) => saveThen(action);
  const navLabel = (id: View) => id === "report" ? "history" : id;

  const nav = (className: string) => <nav className={className} aria-label="Điều hướng chính">
    {navigation.map(item => <a key={item.id} href={`#${item.id}`} aria-current={navLabel(view) === item.id ? "page" : undefined}
      onClick={e => { e.preventDefault(); navigate(item.id); }}>{item.title}{item.id === "learn" && live?.status === "active" && <span className="live-dot" aria-label="đang có phiên học" />}</a>)}
  </nav>;
  const openDrawer = () => drawerRef.current?.showModal();

  const startPage = <div className="page">
    <div className="page-head">
      <div><p className="eyebrow main">Học / Phiên mới</p><h1 className="display">Chọn chủ đề.<br /><span className="accent">Bắt đầu phiên học.</span></h1></div>
    </div>
    <div className="start-grid">
      <section className="start-card" aria-labelledby="start-title">
        <h2 id="start-title" className="title-md">Chủ đề muốn khám phá</h2>
        <label className="sr-only" htmlFor="topic">Chủ đề muốn khám phá</label>
        <div className="start-row">
          <select id="topic" className="input" value={selectedTopic} disabled={!profile || locked || !topics.length} onChange={e => setSelectedTopic(e.target.value)}>
            {!topics.length && <option value="">{profile ? "Chưa có chủ đề" : "Đang tải hồ sơ…"}</option>}
            {groupByGrade(topics).map(([grade, group]) => <optgroup key={grade ?? "other"} label={gradeText(grade)}>{group.map(topic =>
              <option key={topic.topic_id} value={topic.topic_id} disabled={!topic.internal_demo_available}>{topic.title}{!topic.internal_demo_available ? " · Chưa hỗ trợ" : ""}</option>)}</optgroup>)}
          </select>
          <button type="button" className="btn" disabled={!profile || !selectedTopicData?.internal_demo_available || locked} onClick={startLearning}>Bắt đầu học<Icon name="arrow" /></button>
        </div>
        {selectedTopicData && <p className="eyebrow muted">{gradeText(selectedTopicData.grade)} · {selectedTopicData.problem_count} bài tập · {selectedTopicData.tutoring_ready ? "Nội dung đã duyệt" : selectedTopicData.validator_available ? "Bộ chấm thử nghiệm" : "Chưa có bộ chấm"}</p>}
        {selectedTopicData?.reason && <details className="how-to"><summary>Phạm vi chủ đề ↓</summary><p>{selectedTopicData.reason}</p></details>}
        <button type="button" className="text-link plain" onClick={() => navigate("topics")}>Xem tất cả chủ đề →</button>
      </section>
      <section className="recent" aria-labelledby="recent-learn">
        <div className="split-head"><h2 id="recent-learn" className="title-md">Phiên gần đây</h2><button type="button" className="text-link plain" onClick={() => navigate("history")}>Lịch sử →</button></div>
        {!history.length && <p className="empty">Chưa có phiên học đã lưu.</p>}
        <div className="recent-list">{history.slice(0, 3).map((entry, i) => { const status = sessionStatus(entry.status); return <button type="button" className="recent-row" key={entry.session_id} disabled={locked} onClick={() => openEntry(entry)}>
          <span><span className="recent-title">{entryTitle(entry, topics, i, history.length)}</span><span className="eyebrow muted">{dayMonth(entry.created_at)} · {clock(entry.created_at)}</span></span>
          <span className={`status ${status.tone}`}>{entry.status === "completed" ? "Báo cáo →" : status.label}</span>
        </button>; })}</div>
      </section>
    </div>
  </div>;

  const reportPage = report && <LearningReport report={report} topic={sessionTopic} startedAt={session?.created_at}
    onBack={() => navigate("history")} onHome={() => navigate("overview")} onTopics={() => navigate("topics")} />;

  return <div className={inSession ? "app-shell in-session" : "app-shell"}>
    <a className="skip-link" href="#main-content">Đến nội dung chính</a>
    <header className="topbar"><div className="wide topbar-inner">
      <a href="#overview" className="brand" aria-label="Mở, về tổng quan" onClick={e => { e.preventDefault(); navigate("overview"); }}><BrandLogo /></a>
      {nav("nav")}
      <div className="topbar-end">
        {!ready && <span className="offline" role="status">Chưa kết nối</span>}
        <AccountMenu account={account} />
        <button type="button" className="icon-button bare menu-toggle" aria-label="Mở điều hướng" aria-haspopup="dialog" aria-controls="drawer" onClick={openDrawer}><Icon name="menu" size={22} /></button>
      </div>
    </div></header>
    {inSession && live && <div className="session-bar">
      <button type="button" className="icon-button bare" aria-label="Về tổng quan" onClick={() => navigate("overview")}><Icon name="back" size={20} /></button>
      <div className="session-bar-text"><p className="eyebrow main">{sessionCrumb(live, sessionTopic)}</p><p className="session-bar-title">{title}</p></div>
      <button type="button" className="icon-button bare" aria-label="Tùy chọn phiên học" aria-haspopup="dialog" aria-controls="drawer" onClick={openDrawer}><Icon name="more" /></button>
    </div>}
    <dialog id="drawer" className="drawer" ref={drawerRef} aria-label="Điều hướng và tài khoản" onClick={e => { if (e.target === e.currentTarget) drawerRef.current?.close(); }}>
      <div className="drawer-body">
        <div className="drawer-head"><BrandLogo /><button type="button" className="icon-button bare" aria-label="Đóng điều hướng" autoFocus onClick={() => drawerRef.current?.close()}><Icon name="close" /></button></div>
        {inSession && live && <div className="drawer-actions">
          {live.status === "paused" ? <button type="button" className="btn sm outline" disabled={locked} onClick={() => { drawerRef.current?.close(); resume(); }}>Tiếp tục phiên</button>
            : <button type="button" className="btn sm outline" disabled={locked} onClick={() => { drawerRef.current?.close(); act("pause"); }}>Tạm dừng</button>}
          <button type="button" className="btn sm" disabled={locked} onClick={() => { drawerRef.current?.close(); act("finish"); }}>Kết thúc &amp; báo cáo<span aria-hidden="true">→</span></button>
        </div>}
        {nav("")}
        <div className="drawer-account"><strong>{account.display_name}</strong><a href="/account">Đổi mật khẩu</a><button type="button" onClick={logout}>Đăng xuất</button></div>
      </div>
    </dialog>

    <main id="main-content" ref={mainRef} tabIndex={-1} className={`view view-${view}`}>
      {(error || busy || notice) && <div className="wide messages-wrap"><div className="messages">
        {error && <div className="alert" role="alert"><Icon name="info" /><div><strong>Chưa thể hoàn tất thao tác</strong><p>{error}</p><div className="actions">{!pending && !conflict && <button type="button" onClick={reconnect} disabled={busy}>Kết nối lại</button>}{pending && <button type="button" onClick={retry} disabled={busy}>Thử lại yêu cầu</button>}{pending && session && <button type="button" onClick={() => reconcile(true)} disabled={busy}>Kiểm tra trạng thái để sửa</button>}{conflict && session && <button type="button" onClick={() => reconcile(false)} disabled={busy}>Tải trạng thái mới</button>}</div></div></div>}
        {busy && !thinking && <div className="busy-note" role="status"><span className="pulse" aria-hidden="true" />Đang xử lý yêu cầu…</div>}
        {notice && <div className="notice" role="status"><Icon name="check" />{notice}</div>}
      </div></div>}

      {view === "overview" && <Overview name={profile?.display_name || account.display_name} resumable={resumable} topics={topics} progress={progressSummary} history={history}
        onResume={resumeLearning} onTopics={() => navigate("topics")} onChoose={chooseTopic} onOpen={openEntry} onProgress={() => navigate("progress")} onHistory={() => navigate("history")} />}

      {view === "topics" && <TopicCatalogue topics={topics} skills={progressSummary?.skills || []} locked={locked} initialGrade={(sessionTopic || selectedTopicData)?.grade}
        current={live && sessionTopic ? { topicId: sessionTopic.topic_id, label: sessionCrumb(live, sessionTopic).split(" / ").slice(1).join(" / ").toLocaleLowerCase("vi") } : undefined}
        onChoose={chooseTopic} onSuggest={() => { navigate("overview"); requestAnimationFrame(() => document.getElementById("next")?.scrollIntoView()); }} />}

      {view === "history" && <HistoryView history={history} topics={topics} locked={locked} onOpen={openEntry} onNew={() => navigate("topics")} />}

      {view === "progress" && <ProgressView progress={progressSummary} topics={topics} gradeHint={sessionTopic?.grade} hasReport={Boolean(latestDone)}
        onChoose={chooseTopic} onReport={() => latestDone && openEntry(latestDone)} />}

      {view === "report" && (reportPage || <div className="page"><p className="empty"><strong>Chưa có báo cáo được mở</strong>Mở một phiên đã kết thúc từ lịch sử để xem lại từng bài.</p>
        <button type="button" className="btn" onClick={() => navigate("history")}>Xem lịch sử<span aria-hidden="true">→</span></button></div>)}

      {view === "learn" && <>
        {report && session?.status === "completed" ? reportPage : live ? <>
          {selectedTopicData && selectedTopic !== sessionTopicId(live) && <div className="page switch-wrap"><div className="switch-strip">
            <p>Em vừa chọn <b>{selectedTopicData.title}</b>. Bài đang làm vẫn được giữ nguyên.</p>
            <div><button type="button" className="text-link plain" onClick={() => setSelectedTopic(sessionTopicId(live))}>Ở lại bài này</button>
              <button type="button" className="btn xs" disabled={locked || !selectedTopicData.internal_demo_available} onClick={startLearning}>Bắt đầu học</button></div>
          </div></div>}
          <LearnSession session={live} title={title} topic={sessionTopic} draft={draft} setDraft={setDraft} dirty={dirty} locked={locked} thinking={thinking}
            feedbackRef={feedbackRef} onSubmit={submitTurn} onSaveDraft={saveDraft} onAction={act} onResume={resume} onTopics={() => navigate("topics")} />
        </> : startPage}
      </>}
    </main>
    {view === "overview" && <SiteFooter />}
  </div>;
}
