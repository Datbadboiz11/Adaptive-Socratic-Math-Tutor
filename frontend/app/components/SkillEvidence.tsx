import type { SkillReport } from "../lib/api-types";

function ReviewLinks({ skill }: { skill: SkillReport }) {
  const needsReview = new Map<string, number | null>(skill.evidence_turn_ids.map(id => [id, null]));
  const repeated = new Map<string, number | null>();
  const corrected = new Map<string, number | null>();

  for (const diagnosis of skill.diagnoses ?? []) {
    for (const item of diagnosis.evidence) {
      if (item.assessment_status === "verified_correct") {
        if (diagnosis.status === "rejected") corrected.set(item.turn_id, null);
      } else if (diagnosis.status === "supported") {
        repeated.set(item.turn_id, item.first_error_step);
      } else {
        needsReview.set(item.turn_id, item.first_error_step);
      }
    }
  }
  for (const id of repeated.keys()) needsReview.delete(id);

  const groups = [
    ["Cần xem lại", "Xem bài làm", needsReview],
    ["Lỗi lặp lại", "Xem bài làm", repeated],
    ["Đã sửa đúng", "Xem bài đã sửa", corrected],
  ] as const;
  if (!groups.some(([, , turns]) => turns.size > 0)) return null;

  return <>
    <h4>Xem lại bài làm</h4>
    {groups.map(([label, linkText, turns]) => turns.size > 0 && <div className="diagnosis" key={label}>
      <p><strong>{label}</strong></p>
      <ul>{[...turns].map(([id, step], i) => <li key={id}>
        <a href={`#report-turn-${id}`}>{linkText}{turns.size > 1 ? ` ${i + 1}` : ""}</a>
        {step ? ` · Bước ${step}` : ""}
      </li>)}</ul>
    </div>)}
  </>;
}

export function SkillEvidence({ skills }: { skills: SkillReport[] }) {
  return <section aria-label="Bằng chứng theo kỹ năng">{skills.map(skill => <div className="skill-evidence" key={skill.skill_id}>
    <div className="skill-heading"><h3>{skill.title}</h3>{skill.mastery_after !== null && <span className="skill-estimate">Ước lượng: {(skill.mastery_after * 100).toFixed(1)}%</span>}</div>
    {skill.mastery_after !== null && <div className="meter" role="meter" aria-label={`Ước lượng ${skill.title}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Number((skill.mastery_after * 100).toFixed(1))}><span style={{ width: `${Math.min(100, Math.max(0, skill.mastery_after * 100))}%` }} /></div>}
    <p>{skill.independent_correct} bài tự làm đúng (trong đó {skill.repeat_or_near_correct} bài lặp hoặc gần) · {skill.assisted_correct} bài đúng sau hỗ trợ.</p>
    <p>{skill.incorrect_submissions} lượt chưa đúng · {skill.unverified_submissions} lượt chưa xác minh.</p>
    {skill.mastery_before === null ? <p className="muted">Chưa có bằng chứng đủ điều kiện để ước lượng mức nắm vững kỹ năng này.</p> : <>
      <p>{skill.observation_ids.length} bằng chứng trong phiên; số bằng chứng tích lũy từ {skill.evidence_count_before} đến {skill.evidence_count_after}.</p>
      <p>Ước lượng mức nắm vững từ {((skill.mastery_before ?? 0) * 100).toFixed(1)}% đến {((skill.mastery_after ?? 0) * 100).toFixed(1)}%. Đây là ước lượng từ tham số khởi tạo, không phải điểm số hay kết luận thành thạo.</p>
      {skill.other_session_observations > 0 && <p>Có {skill.other_session_observations} bằng chứng từ phiên khác xen kẽ; thay đổi trên không chỉ thuộc phiên này.</p>}
    </>}
    {skill.parameter_version && <details className="bkt-provenance"><summary>Tham số và thời điểm cập nhật BKT</summary>
      <dl><dt>Phiên bản tham số</dt><dd>{skill.parameter_version}</dd>
        <dt>Nguồn tham số</dt><dd>{skill.parameter_source || "Chưa có dữ liệu nguồn tham số."}</dd>
        <dt>Cập nhật bằng chứng gần nhất trong phiên</dt><dd>{skill.updated_at ? <time dateTime={skill.updated_at}>{new Date(skill.updated_at).toLocaleString("vi-VN", { timeZone: "Asia/Bangkok" })}</time> : "Chưa có thời điểm cập nhật."}</dd></dl>
    </details>}
    <ReviewLinks skill={skill} />
  </div>)}</section>;
}
