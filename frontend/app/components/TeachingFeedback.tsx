"use client";
import { useEffect, useState } from "react";
import type { TurnPublic } from "../lib/api-types";
import { clock, pad } from "../lib/format";
import { Formula, MathText } from "./MathText";

export function sourceLabel(source: string) {
  if (source === "reviewed_kb" || source === "reviewed_hint" || source === "reviewed_pack") return null;
  return ({
    assessment_feedback: "Phản hồi từ bộ chấm", gemini: "Gemini · câu trả lời thuộc danh sách cho phép",
    openai: "OpenAI · cách diễn đạt đã được kiểm tra", draft_template: "Mẫu gợi mở thử nghiệm · chưa duyệt chuyên môn",
  })[source] || "Thông báo lưu trữ";
}

const ASSESSMENT: Record<string, string> = {
  verified_correct: "✓ Đúng", verified_incorrect: "Chưa đúng", needs_clarification: "Cần viết rõ hơn", unverified: "Chưa xác minh",
};

function Source({ turn }: { turn: TurnPublic }) {
  const label = sourceLabel(turn.response.response_source);
  return label ? <p className="turn-source">{label}</p> : null;
}

function Steps({ turn }: { turn: TurnPublic }) {
  const wrong = turn.assessment.assessment_status === "verified_incorrect" ? turn.assessment.first_error_step : null;
  return <ol className="steps">{turn.steps.map((step, i) => <li key={i} className={wrong === i + 1 ? "wrong" : undefined}>
    <span className="step-n" aria-label={`Bước ${i + 1}`}>{pad(i + 1)}</span>
    <span className="step-math"><Formula value={step} /></span>
    {wrong === i + 1 && <span className="step-flag">← Xem lại bước này</span>}
  </li>)}</ol>;
}

export function TutorTurn({ turn }: { turn: TurnPublic }) {
  const refs = turn.response.content_refs;
  const message = turn.response.message.replace(
    "Chưa có nội dung đã duyệt phù hợp cho yêu cầu này.", "Gia sư chưa có câu trả lời phù hợp.",
  );
  if (turn.action === "submit") {
    const status = turn.assessment.assessment_status;
    return <>
      <article className="turn-submit">
        <p className="turn-meta"><span>{clock(turn.created_at)} / Em gửi bài</span><span className={`turn-status ${status}`}>{ASSESSMENT[status] || ASSESSMENT.unverified}</span></p>
        <Steps turn={turn} />
      </article>
      <article className="turn-tutor">
        <p className="turn-meta"><span className="who"><span className="sq" aria-hidden="true" />Gia sư Mở</span></p>
        <p className="turn-text"><MathText text={message} /></p>
        <Source turn={turn} />
      </article>
    </>;
  }
  const label = turn.action === "request_hint" ? `Gợi ý ${pad(turn.response.hint_level)}`
    : turn.action === "request_explanation" ? "Giải thích khái niệm" : "Ví dụ khác · khác bài đang làm";
  return <article className="turn-help">
    <p className="turn-meta"><span className="help-label">{label}</span><span>{turn.action === "request_hint" ? "Em đã xin gợi ý" : "Em đã hỏi"}</span></p>
    <p className="turn-text"><MathText text={message} /></p>
    {refs.length > 0 && <p className="help-source">Từ bài học: {refs.map((ref, i) => <span key={`${ref.content_id}:${ref.content_version}`} title={`Phiên bản ${ref.content_version}`}>{i > 0 && ", "}<b>{ref.title.replace(/Nội dung đã duyệt$/, "Kiến thức liên quan")}</b></span>)}</p>}
    <Source turn={turn} />
    {turn.response.counts_as_assistance && turn.action !== "request_hint" && <p className="turn-source">Được ghi nhận là hỗ trợ cho bài hiện tại.</p>}
  </article>;
}

export function ThinkingNote() {
  const [slow, setSlow] = useState(false);
  useEffect(() => { const timer = setTimeout(() => setSlow(true), 8000); return () => clearTimeout(timer); }, []);
  return <p className="tutor-wait thinking" role="status"><span className="pulse" aria-hidden="true" />
    {slow ? "Gia sư đang cân nhắc kỹ cách gợi ý cho em, chờ thêm chút nhé." : "Gia sư đang đọc bài làm của em…"}</p>;
}
