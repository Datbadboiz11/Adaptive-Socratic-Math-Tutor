/** Decorative mathematical diagrams, never representations of student data. */
export function LearningEmptyIllustration({ variant }: { variant: "notebook" | "growth" }) {
  return <svg className="learning-empty-illustration" width="120" height="80" viewBox="0 0 120 80" fill="none" aria-hidden="true" focusable="false">
    {variant === "notebook" ? <>
      <rect x="31" y="9" width="59" height="62" rx="7" className="illustration-fill" />
      <g className="illustration-stroke" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
        <rect x="26" y="5" width="59" height="62" rx="7" />
        <path d="M36 18h25M36 52h38M36 59h25" />
        <path d="m39 30 10 12m0-12L39 42M58 32h13M58 39h13" />
      </g>
      <circle cx="86" cy="48" r="13" fill="var(--annotation)" />
      <path d="m81 48 4 4 6-8" className="illustration-stroke" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </> : <>
      <path d="M26 51h31V28h34" className="illustration-stroke" strokeWidth="1.5" />
      <circle cx="26" cy="51" r="12" className="illustration-fill" />
      <circle cx="57" cy="28" r="12" fill="var(--annotation)" />
      <circle cx="91" cy="28" r="12" className="illustration-fill" />
      <path d="m22 47 8 8m0-8-8 8m64-19 4 4 6-8" className="illustration-stroke" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="57" cy="28" r="3" fill="var(--illustration-stroke)" />
      <path d="M18 71h82" className="illustration-stroke" strokeOpacity=".25" />
    </>}
  </svg>;
}
