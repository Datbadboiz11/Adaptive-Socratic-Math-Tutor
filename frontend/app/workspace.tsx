"use client";
import { useEffect, useRef, useState } from "react";
import type { SessionView, SkillMastery } from "./lib/api-types";
import { useTutorSession } from "./hooks/useTutorSession";
import { LearningReport } from "./components/LearningReport";
import { TeachingFeedback } from "./components/TeachingFeedback";
import { Formula, MathText } from "./components/MathText";
import { ProblemFormula } from "./components/ProblemFormula";
import { Icon, type IconName } from "./components/Icon";
import { MasteryOverview } from "./components/MasteryOverview";
import { SessionHistory } from "./components/SessionHistory";
import { MathIllustration } from "./components/MathIllustration";
import { BrandLogo } from "./components/BrandLogo";

type Problem = SessionView["problem"];
type View = "overview" | "learn" | "topics" | "history" | "progress";
const compactNavigation = "(max-width: 1080px)";
const navigation: { id: View; title: string; icon: IconName }[] = [
  { id: "overview", title: "Tổng quan", icon: "overview" },
  { id: "learn", title: "Không gian học", icon: "book" },
  { id: "topics", title: "Khám phá chủ đề", icon: "layers" },
  { id: "history", title: "Lịch sử học tập", icon: "history" },
  { id: "progress", title: "Tiến độ của em", icon: "chart" },
];
const MOVE_LABELS: Record<NonNullable<SessionView["move"]>, string> = {
  review_prerequisite: "Đang ôn kiến thức nền", return_to_parent: "Đã quay lại bài gốc", advance_concept: "Chủ đề mới",
};
const assessmentLabel = (status: string) => ({ verified_correct: "Đã xác minh đúng", verified_incorrect: "Cần kiểm tra lại", needs_clarification: "Cần viết rõ hơn", unverified: "Chưa xác minh" }[status] || "Chưa xác minh");
const answerFormats: Record<string, string> = {
  numeric: "Nhập một giá trị số.", evaluate: "Nhập giá trị chính xác. Có thể viết phân số bằng dấu /.",
  fraction_compare: "Nhập hai phân số đã quy đồng với dấu <, > hoặc = ở giữa.",
  number_conversion: "Nhập đúng dạng đề yêu cầu. Dùng / cho phân số và % cho phần trăm.",
  polynomial: "Nhập đa thức đã khai triển và thu gọn, chẳng hạn dùng x*x hoặc x^2 cho số mũ hai.",
  factored_polynomial: "Nhập dạng tích, đặt đa thức còn lại trong ngoặc.",
  rational_operation: "Nhập tử|mẫu;{các giá trị bị loại}. Dùng | để ngăn tử với mẫu.",
  word_equation: "Nhập x; đơn vị; nguyên dương; phương trình.",
  quadratic_roots: "Nhập biệt thức;{các nghiệm}. Dùng sqrt(n) cho căn chính xác hoặc {} khi tập nghiệm rỗng.",
  linear_elimination: "Nhập hai hệ số nhân và cặp nghiệm theo mẫu m,n;(x,y).",
  function_domain: "Dùng ký hiệu khoảng, chẳng hạn [a,+∞), hoặc viết R∖{a} khi loại a.",
  quadratic_vertex: "Nhập cặp (hoành độ,tung độ).", quadratic_axis: "Nhập phương trình trục theo mẫu x = số.",
  exponent_numeric: "Nhập cơ số^số mũ = giá trị; tập xác định. Dùng R cho tập số thực.",
  square_root: "Nhập căn bậc hai số học đã rút gọn, chẳng hạn 7/8 hoặc sqrt(2).",
  rational_simplify: "Nhập tử|mẫu; {các giá trị bị loại}, chẳng hạn 2|1; {-5}.",
  rational_equation: "Nhập x!=các giá trị bị loại; S={các nghiệm}. Dùng x!=none nếu không có giá trị bị loại.",
  linear_substitution: "Nhập biến; số phương trình dùng để thế; cặp nghiệm (x,y), chẳng hạn x; 1; (2,3).",
  linear_function_sign: "Nhập x=nghiệm; positive:x>nghiệm; negative:x<nghiệm. Chọn chiều dấu theo đề.",
  quadratic_sign: "Nhập roots={nghiệm}; signs=dãy dấu; solution=khoảng nghiệm nếu đề hỏi bất phương trình.",
  special_factoring: "Nhập biểu thức đã phân tích thành nhân tử, dùng dấu * và ngoặc.",
  product_equation: "Nhập tập nghiệm trong ngoặc nhọn, phân cách bằng dấu phẩy hoặc chấm phẩy; dùng {} nếu vô nghiệm.",
  vieta: "Nhập S=...; P=..., x=..., hoặc phương trình đã khai triển bằng 0 theo yêu cầu đề.",
  quadratic_monotonic: "Nhập khoảng đồng biến và nghịch biến theo dạng khoảng trong đề.",
  slope_intercept: "Nhập a=hệ số góc; b=tung độ gốc, theo mẫu a=-1/2; b=5.",
  linear_inequality: "Nhập bất đẳng thức nghiệm, chẳng hạn x<6 hoặc -4>=x.",
  log_value: "Nhập giá trị logarit đã tính ở dạng số hoặc phân số tối giản.",
  exp_log_equation: "Nhập nghiệm dạng x=..., hoặc biểu thức mũ/logarit bằng giá trị theo yêu cầu đề.",
};
function answerHelp(problem: Problem) {
  if (!("task" in problem)) return "Viết một phương trình mỗi dòng. Nhấn Ctrl + Enter để gửi bài.";
  const format = problem.task.kind === "exponent_numeric" && problem.task.expression.startsWith("base;")
    ? "Nhập R hoặc ‘không phải hàm số mũ’ theo yêu cầu của đề." : answerFormats[problem.task.kind];
  return `Bộ chấm xác minh tuần tự từng dòng. ${format || "Nhập theo định dạng trong đề."} Nhấn Ctrl + Enter để gửi bài.`;
}
function sessionMastery(session: SessionView | null): SkillMastery[] {
  return (session?.mastery || []).flatMap(item => {
    if (typeof item.skill_id !== "string" || (item.mastery !== null && (typeof item.mastery !== "number" || !Number.isFinite(item.mastery)))) return [];
    return [{ skill_id: item.skill_id, mastery: item.mastery as number | null,
      evidence_count: typeof item.evidence_count === "number" ? item.evidence_count : 0,
      parameter_version: typeof item.parameter_version === "string" ? item.parameter_version : null,
      status: item.mastery !== null && typeof item.evidence_count === "number" && item.evidence_count >= 3 ? "estimated" as const : "insufficient_data" as const }];
  });
}
export default function Workspace({ initialReady }: { initialReady: boolean }) {
  const { profiles, topics, selectedTopic, setSelectedTopic, selectedTopicData, profile, history,
    session, draft, setDraft, report, progressSummary, busy, error, notice, conflict, pending, ready, dirty, locked,
    feedbackRef, retry, reconnect, reconcile, selectProfile, startSession, openSession, submitTurn, saveThen, saveDraft, resume,
  } = useTutorSession(initialReady);
  const [view, setView] = useState<View>("overview");
  const [search, setSearch] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const mainRef = useRef<HTMLElement>(null);
  const drawerRef = useRef<HTMLDialogElement>(null);
  const previousView = useRef<View>(view);

  useEffect(() => {
    const sync = () => {
      const next = window.location.hash.slice(1);
      if (navigation.some(item => item.id === next)) setView(next as View);
      else if (!next) setView("overview");
    };
    sync();
    window.addEventListener("hashchange", sync);
    const media = window.matchMedia(compactNavigation);
    const closeOnResize = () => { if (!media.matches) drawerRef.current?.close(); };
    media.addEventListener("change", closeOnResize);
    return () => { window.removeEventListener("hashchange", sync); media.removeEventListener("change", closeOnResize); };
  }, []);
  useEffect(() => {
    if (previousView.current === view) return;
    previousView.current = view;
    mainRef.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [view]);
  const navigate = (next: View) => {
    drawerRef.current?.close();
    if (next === view) requestAnimationFrame(() => mainRef.current?.focus());
    setView(next);
    window.location.hash = next;
  };
  const startLearning = async () => { await startSession(); navigate("learn"); };
  const openLearning = async (id: string) => { await openSession(id); navigate("learn"); };
  const approvedExercise = Boolean(session && "task" in session.problem);
  const exerciseTitle = session && ("equation" in session.problem ? "Phương trình bậc nhất" :
    topics.find(topic => topic.topic_id === `TOPIC-${session.problem.concept_id}`)?.title || `Bài luyện ${session.problem.concept_id}`);
  const mastery = progressSummary ? progressSummary.skills : (report?.mastery || sessionMastery(session));
  const masterySkills = progressSummary?.skills.length ? progressSummary.skills : report?.skills;
  const completed = history.filter(item => item.status === "completed").length;
  const active = history.filter(item => item.status !== "completed").length;
  const topicResults = topics.filter(topic => topic.title.toLocaleLowerCase("vi").includes(search.toLocaleLowerCase("vi")));
  const dateLabel = new Date().toLocaleDateString("vi-VN", { timeZone: "Asia/Bangkok", day: "numeric", month: "long" });

  const brand = <a href="#overview" className="brand" aria-label="Mở, tổng quan" onClick={e => { e.preventDefault(); navigate("overview"); }}><BrandLogo /></a>;
  const navigationMenu = (className: string) => <nav className={className} aria-label="Điều hướng chính">
    {navigation.map(item => <a key={item.id} href={`#${item.id}`} className="nav-link" aria-current={view === item.id ? "page" : undefined} onClick={e => { e.preventDefault(); navigate(item.id); }}>
      <Icon name={item.icon} size={18} />
      <span>{item.title}</span>
      {item.id === "learn" && session?.status === "active" && <span className="active-dot" aria-hidden="true" />}
    </a>)}
  </nav>;
  const profileControl = (id: string) => <div className="profile-block">
    <span className="avatar" aria-hidden="true">{profile?.display_name.slice(0, 1).toLocaleUpperCase("vi") || "M"}</span>
    <div>
      <label htmlFor={id}>Hồ sơ học tập <span className="demo-label">Demo</span></label>
      <select id={id} value={profile?.student_id || ""} disabled={locked} onChange={e => selectProfile(e.target.value)}>
        <option value="">Chọn hồ sơ</option>
        {profiles.map(p => <option key={p.student_id} value={p.student_id}>{p.display_name}</option>)}
      </select>
    </div>
  </div>;
  const topicPicker = <div className="topic-picker">
    <div className="study-fields"><div className="study-field profile-field"><label htmlFor="study-profile">Hồ sơ học tập <span className="demo-label">Demo</span></label><select id="study-profile" value={profile?.student_id || ""} disabled={locked || !profiles.length} onChange={e => selectProfile(e.target.value)}><option value="">{profiles.length ? "Chọn hồ sơ của em" : "Kết nối để tải hồ sơ"}</option>{profiles.map(p => <option key={p.student_id} value={p.student_id}>{p.display_name}</option>)}</select></div>
    <div className="study-field subject-field"><label htmlFor="topic">Chủ đề muốn khám phá</label><select id="topic" value={selectedTopic} disabled={!profile || locked || !topics.length} onChange={e => setSelectedTopic(e.target.value)}>
      {!topics.length && <option value="">{profile ? "Chưa có chủ đề" : "Chọn hồ sơ trước khi bắt đầu"}</option>}
      {topics.map(topic => <option key={topic.topic_id} value={topic.topic_id} disabled={!topic.internal_demo_available}>{topic.title}{!topic.internal_demo_available ? " · Chưa hỗ trợ" : ""}</option>)}
    </select></div><button className="primary start-study" disabled={!profile || !selectedTopicData?.internal_demo_available || locked} onClick={startLearning}><Icon name="play" size={16} />Bắt đầu học</button></div>
    {selectedTopicData && <p className="topic-detail">{selectedTopicData.problem_count} bài tập <span aria-hidden="true">/</span> {selectedTopicData.tutoring_ready ? "Nội dung đã duyệt" : selectedTopicData.validator_available ? "Bộ chấm thử nghiệm" : "Chưa có bộ chấm"}</p>}
    {selectedTopicData?.reason && <details className="topic-scope"><summary>Phạm vi chủ đề</summary><p>{selectedTopicData.reason}</p></details>}
    {!profile && <p className="input-help"><Icon name="info" size={14} /> Chọn hồ sơ demo để lưu bài làm và tiếp tục ở lần học sau.</p>}
  </div>;
  const historyPanel = (limit?: number, onStart?: () => void) => <SessionHistory history={history} limit={limit} currentId={session?.session_id} locked={locked} onOpen={openLearning} onStart={onStart} />;
  const canResume = session && session.status !== "completed";
  const introduction = (Heading: "h1" | "h2") => <section className="learning-invitation" aria-labelledby="invitation-title">
    <div className="invitation-copy">
      {Heading === "h1" && <p className="invitation-label">Không gian học</p>}
      <Heading id="invitation-title" className="invitation-title"><span>Mở một bài toán.</span><span>Khám phá cách nghĩ.</span></Heading>
      <p className="invitation-description">Bắt đầu từ điều em hiểu. Gia sư Mở sẽ đặt câu hỏi để em tự tìm ra cách giải.</p>
      <button className="text-button invitation-action" onClick={() => navigate(canResume ? "learn" : "topics")}>
        {canResume ? "Học tiếp" : "Khám phá chủ đề"}<Icon name="arrow" size={18} />
      </button>
    </div>
    <div className="math-study"><MathIllustration /></div>
  </section>;

  const startPanel = <section className="panel start-panel" aria-labelledby="start-title">
    <div className="start-panel-heading"><div><h2 id="start-title">Bắt đầu phiên học</h2><p>Chọn hồ sơ và chủ đề.</p></div><Icon name="book" size={23} /></div>
    {topicPicker}
  </section>;

  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Đến nội dung chính</a>
    <header className="topbar"><div className="topbar-inner">
      {brand}
      {navigationMenu("desktop-nav")}
      <div className="topbar-meta">
        <span className={ready ? "connection online" : "connection offline"} role="status"><span aria-hidden="true" />{ready ? "Đã kết nối" : "Chưa kết nối"}</span>
        <div className="desktop-profile">{profileControl("profile")}</div>
        <button className="icon-button mobile-menu" aria-label="Mở điều hướng" aria-haspopup="dialog" aria-controls="mobile-navigation" aria-expanded={drawerOpen} onClick={() => { drawerRef.current?.showModal(); setDrawerOpen(true); }}><Icon name="menu" /></button>
      </div>
    </div></header>
    <dialog id="mobile-navigation" className="mobile-drawer" ref={drawerRef} aria-label="Điều hướng và hồ sơ học tập" onClose={() => setDrawerOpen(false)} onClick={e => { if (e.target === e.currentTarget) drawerRef.current?.close(); }}>
      <div className="drawer-content">
        <div className="drawer-heading">{brand}<button className="icon-button" aria-label="Đóng điều hướng" autoFocus onClick={() => drawerRef.current?.close()}><Icon name="close" /></button></div>
        {navigationMenu("drawer-nav")}
        {profileControl("profile-mobile")}
      </div>
    </dialog>
      <main className="workspace" id="main-content" ref={mainRef} tabIndex={-1}>
        <div className="system-messages">
          {error && <div className="alert" role="alert"><Icon name="info" /><div><strong>Chưa thể hoàn tất thao tác</strong><p>{error}</p><div className="actions">{!pending && !conflict && <button onClick={reconnect} disabled={busy}>Kết nối lại</button>}{pending && <button onClick={retry} disabled={busy}>Thử lại yêu cầu</button>}{pending && session && <button onClick={() => reconcile(true)} disabled={busy}>Kiểm tra trạng thái để sửa</button>}{conflict && session && <button onClick={() => reconcile(false)} disabled={busy}>Tải trạng thái mới</button>}</div></div></div>}
          {busy && <div className="busy-note" role="status"><span className="loading-dot" />Đang xử lý yêu cầu…</div>}
          {notice && <div className="notice" role="status"><Icon name="check" size={18} />{notice}</div>}
        </div>

        {view === "overview" && <>
          <div className="page-heading"><div><h1>{profile ? `Chào ${profile.display_name}.` : "Chào em, cùng mở bài nhé."}</h1><p>Một khoảng tập trung, thêm một điều em hiểu.</p></div><time className="heading-date"><Icon name="calendar" size={17} />{dateLabel}</time></div>
          {introduction("h2")}
          {startPanel}
          <div className="dashboard-section-heading"><h2>Hành trình học tập</h2><button className="text-button" onClick={() => navigate("progress")}>Xem tiến độ<Icon name="chart" size={16} /></button></div>
          <div className="stat-grid" aria-label="Tổng quan học tập">{([
            ["history", history.length, "Phiên học đã lưu", "Hành trình của em"],
            ["check", completed, "Phiên đã hoàn thành", "Từng bước tiến về phía trước"],
            ["book", active, "Phiên có thể tiếp tục", "Trở lại bất cứ lúc nào"],
          ] as const).map(([icon, value, label, detail]) => <div className="stat" key={label}><span className="stat-label">{label}</span><span className="stat-icon"><Icon name={icon} /></span><strong>{value}</strong><small>{detail}</small></div>)}</div>
          <div className="dashboard-columns"><section className="panel recent-panel"><div className="section-head"><h2>Gần đây em đã học</h2><button className="text-button" onClick={() => navigate("history")}>Xem tất cả<Icon name="arrow" size={16} /></button></div><p className="section-description">Bài đang làm và những phiên học đã lưu.</p>{historyPanel(3, () => navigate("learn"))}</section><MasteryOverview mastery={mastery} skills={masterySkills} currentSkill={session && exerciseTitle ? { id: session.problem.primary_skill_id, title: exerciseTitle } : undefined} /></div>
          <div className="learning-principle"><Icon name="message" /><p><strong>Một gợi ý đúng lúc, một cách nghĩ mới.</strong> Em có thể xin gợi ý, lưu bài đang làm và tiếp tục khi sẵn sàng.</p></div>
        </>}

        {view === "topics" && <>
          <div className="page-heading"><div><h1>Khám phá chủ đề</h1><p>Chọn một chủ đề để bắt đầu từ những điều em muốn hiểu rõ hơn.</p></div></div>
          <div className="catalogue-toolbar"><label className="search-field"><Icon name="search" /><span className="sr-only">Tìm chủ đề</span><input type="search" value={search} onChange={e => setSearch(e.target.value)} placeholder="Tìm tên chủ đề…" /></label><span className="muted" role="status">{topicResults.length} chủ đề</span></div>
          {!topics.length && <section className="panel empty-state"><Icon name="book" size={32} /><h2>{profile ? "Chưa tải được chủ đề" : "Chọn hồ sơ để khám phá"}</h2><p>{profile ? "Kiểm tra kết nối và thử lại sau." : "Chọn hồ sơ demo trong thanh điều hướng để xem các chủ đề hiện có."}</p></section>}
          {!!topics.length && !topicResults.length && <section className="panel empty-state"><Icon name="search" size={32} /><h2>Chưa tìm thấy chủ đề</h2><p>Thử một từ khóa ngắn hơn hoặc xem lại toàn bộ chủ đề.</p><button onClick={() => setSearch("")}>Xóa tìm kiếm</button></section>}
          <div className="topic-grid">{topicResults.map(topic => <article className="panel topic-card" key={topic.topic_id}><div className="section-head"><span className="topic-icon"><Icon name="book" size={23} /></span><span className={topic.internal_demo_available ? "pill success" : "pill neutral"}>{topic.internal_demo_available ? "Có thể luyện tập" : "Chưa hỗ trợ"}</span></div><h2>{topic.title}</h2><p>{topic.problem_count} bài tập trong chủ đề</p><details><summary>{topic.tutoring_ready ? "Nội dung đã duyệt" : "Phạm vi thử nghiệm"}</summary><p>{topic.reason}</p></details><button disabled={locked || !topic.internal_demo_available} onClick={() => { setSelectedTopic(topic.topic_id); navigate("learn"); }}>Chọn chủ đề</button></article>)}</div>
        </>}

        {view === "history" && <>
          <div className="page-heading"><div><h1>Lịch sử học tập</h1><p>Tiếp tục bài đang làm hoặc mở lại báo cáo của một phiên đã kết thúc.</p></div><button onClick={() => navigate("learn")}><Icon name="plus" size={18} />Phiên học mới</button></div>
          <section className="panel"><div className="section-head"><h2>Các phiên đã lưu</h2><span className="pill neutral">{history.length} phiên</span></div>{historyPanel(undefined, () => navigate("learn"))}</section>
        </>}

        {view === "progress" && <>
          <div className="page-heading"><div><h1>Tiến độ của em</h1><p>Xem bằng chứng học tập và những kỹ năng cần tiếp tục khám phá.</p></div><button onClick={() => navigate("learn")}><Icon name="book" size={18} />Trở lại học tập</button></div>
          <MasteryOverview mastery={mastery} skills={masterySkills} currentSkill={session && exerciseTitle ? { id: session.problem.primary_skill_id, title: exerciseTitle } : undefined} />
          {report ? <LearningReport report={report} /> : <section className="panel"><div className="section-head"><h2>Báo cáo phiên học</h2><Icon name="chart" /></div><div className="empty-state compact"><h3>{session ? "Báo cáo sẽ sẵn sàng khi kết thúc phiên" : "Chưa có báo cáo được mở"}</h3><p>{session ? "Tiếp tục làm bài rồi chọn “Kết thúc & xem báo cáo” để nhìn lại từng bước." : "Mở một phiên đã kết thúc từ lịch sử để xem kết quả và bằng chứng theo kỹ năng."}</p><button onClick={() => navigate(session ? "learn" : "history")}>{session ? "Tiếp tục học" : "Xem lịch sử"}</button></div></section>}
        </>}

        {view === "learn" && <>
          {!session ? <>
            {introduction("h1")}
            <div className="learn-entry">
              {startPanel}
              <section className="panel learn-history" aria-labelledby="recent-title">
                <div className="section-head"><h2 id="recent-title">Phiên học gần đây</h2><Icon name="history" size={21} /></div>
                {historyPanel(3)}
                {history.length > 3 && <button className="text-button" onClick={() => navigate("history")}>Xem lịch sử<Icon name="arrow" size={16} /></button>}
              </section>
            </div>
          </> : <div className="page-heading session-heading"><div><h1>Không gian học</h1></div><span className="pill neutral"><Icon name="clock" size={15} />{session.status === "paused" ? "Đang tạm dừng" : session.status === "completed" ? "Đã kết thúc" : "Phiên đang học"}</span></div>}
          {session && report && startPanel}
          {session && !report && <>
            <details className="session-topic-switch"><summary>Chọn chủ đề và mở phiên mới</summary><div className="panel">{topicPicker}</div></details>
            <div className="learning-grid">
              <article className="panel exercise"><div className="section-head exercise-status"><span className={session.review_status === "human_approved" ? "pill success" : "pill warning"}>{session.review_status === "human_approved" ? "Nội dung đã duyệt" : "Nội dung thử nghiệm"}</span>{session.move && <span className="pill neutral">{MOVE_LABELS[session.move]}</span>}</div>
                <h2>{exerciseTitle}</h2><div className="problem-prompt"><MathText text={session.problem.prompt} /></div>
                {"equation" in session.problem ? <div className="problem-formula"><Formula value={session.problem.equation} /></div> : <ProblemFormula problem={session.problem} />}
                <div className="editor-heading"><label htmlFor="draft">{approvedExercise ? "Bài làm của em" : "Các bước làm của em"}</label><span className="editor-shortcut">Ctrl + Enter để gửi</span></div>
                <textarea id="draft" rows={7} maxLength={2000} value={draft} disabled={session.status !== "active" || locked} onChange={e => setDraft(e.target.value)} onKeyDown={e => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); submitTurn(); } }} aria-describedby="draft-help" placeholder="Viết mỗi bước trên một dòng…" />
                <p id="draft-help" className="input-help"><MathText text={answerHelp(session.problem)} /></p>
                <div className="draft-meta"><span><Icon name={dirty ? "clock" : "check"} size={14} />{dirty ? "Chưa lưu thay đổi" : "Đã lưu trên máy chủ"}</span><span>{draft.length}/2000 ký tự</span></div>
                {session.status === "paused" ? <button className="primary" disabled={locked} onClick={resume}><Icon name="play" size={17} />Tiếp tục phiên</button> : <div className="editor-actions"><button disabled={locked || !dirty || session.status !== "active"} onClick={saveDraft}><Icon name="save" size={17} />Lưu nháp</button><button className="primary" disabled={locked || !draft.trim() || session.status !== "active"} onClick={submitTurn}>{session.tutoring_enabled ? "Gửi bài" : "Gửi bài để lưu"}<Icon name="send" size={17} /></button></div>}
                <div className="exercise-footer"><span className="muted">Em có thể dừng và quay lại sau.</span><button className="text-button" disabled={locked || session.status !== "active"} onClick={() => saveThen("pause")}><Icon name="pause" size={16} />Tạm dừng</button></div>
              </article>
              <aside className="tutor-column" aria-label="Gia sư đồng hành">
                <section className="panel tutor-card"><div className="tutor-heading"><span className="tutor-avatar"><Icon name="lightbulb" size={23} /></span><div><h2>Gia sư Mở</h2><span>Gợi mở để em tự khám phá</span></div></div>
                  {session.tutoring_enabled && session.turns.length > 0 ? <div className="tutor-panel" ref={feedbackRef} tabIndex={-1} aria-live="polite" aria-label="Phản hồi mới nhất từ gia sư"><TeachingFeedback response={session.turns[session.turns.length - 1].response} /></div> : <div className="tutor-welcome"><p>{session.tutoring_enabled ? "Em sẽ bắt đầu từ đâu?" : "Phiên này chỉ lưu trữ bài làm."}</p><span>{session.tutoring_enabled ? "Viết bước đầu tiên em nghĩ tới. Nếu cần, hãy xin một gợi ý nhỏ để tìm hướng đi." : "Phản hồi gia sư không khả dụng cho phiên lưu trữ cũ."}</span></div>}
                  {session.tutoring_enabled && <div className="tutor-tools">
                    <button disabled={locked || session.status !== "active"} onClick={() => saveThen("request_hint")}
                      aria-description={`Mức hỗ trợ hiện tại ${session.hint_level} trên 4`}>
                      <Icon name="lightbulb" size={18} />Xin gợi ý
                      <span className="hint-count" aria-hidden="true">Mức {session.hint_level}/4</span>
                    </button>
                    {approvedExercise && <>
                      <button disabled={locked || session.status !== "active"} onClick={() => saveThen("request_explanation")}>
                        <Icon name="book" size={18} />Giải thích khái niệm
                      </button>
                      <button disabled={locked || session.status !== "active"} onClick={() => saveThen("request_example")}>
                        <Icon name="layers" size={18} />Xem ví dụ khác
                      </button>
                    </>}
                  </div>}
                </section>
                <div className="study-note"><Icon name="info" size={18} /><p>Gợi ý giúp em tìm hướng đi. Bài tự làm và bài có hỗ trợ được ghi nhận riêng.</p></div>
              </aside>
            </div>
            <section className="panel conversation"><div className="section-head"><h2>Nhật ký phiên</h2><span className="pill neutral">{session.turns.length} lượt trao đổi</span></div>
              {!session.turns.length && <div className="empty-state compact"><Icon name="message" size={26} /><p>Bài làm và phản hồi sẽ được lưu tại đây.<br />Lưu nháp không tạo lượt chấm hay bằng chứng học tập.</p></div>}
              {session.turns.map((turn, index) => <div className="turn" key={turn.turn_id}>
                {turn.action === "submit" && <div className="student-message"><div className="message-heading"><span><Icon name="book" size={16} />Bài làm của em</span><span className={turn.assessment.assessment_status === "verified_correct" ? "pill success" : "pill neutral"}>{assessmentLabel(turn.assessment.assessment_status)}{turn.assessment.first_error_step ? ` · Bước ${turn.assessment.first_error_step}` : ""}</span></div><div className="math-steps">{turn.steps.map((step, i) => <div key={i}><span className="step-index" aria-label={`Bước ${i + 1}`}>{i + 1}</span><Formula value={step} /></div>)}</div></div>}
                <div className="tutor-message"><div className="message-heading"><span><Icon name="lightbulb" size={17} />Gia sư Mở</span><span className="muted">Lượt {index + 1}</span></div><TeachingFeedback response={turn.response} /></div>
              </div>)}
              <div className="session-actions"><button disabled={locked || session.status !== "active" || session.available_next === 0} onClick={() => saveThen("next")}>Thử bài tiếp ({session.available_next})</button><button disabled={locked} onClick={() => saveThen("finish")}><Icon name="chart" size={17} />Kết thúc & xem báo cáo</button></div>
            </section>
          </>}
          {report && <LearningReport report={report} />}
        </>}
        <footer className="app-footer"><span className="footer-brand"><BrandLogo compact /></span><span>Học từ cách nghĩ, tiến bộ từng bước.</span><details><summary>Về bản thử nghiệm</summary><p>Bản thử nội bộ. Phạm vi chấm và trạng thái duyệt được ghi theo chủ đề. Nguồn phản hồi được ghi ở mỗi lượt trao đổi.</p></details></footer>
      </main>
  </div>;
}
