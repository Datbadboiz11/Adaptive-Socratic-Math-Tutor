export function MathIllustration() {
  return <svg className="math-illustration" viewBox="0 0 472 320" fill="none" aria-hidden="true" focusable="false">
    <defs>
      <pattern id="math-grid" width="24" height="24" patternUnits="userSpaceOnUse">
        <path d="M24 0H0V24" stroke="currentColor" strokeOpacity=".16" />
      </pattern>
    </defs>
    <rect x="48" y="24" width="360" height="264" fill="url(#math-grid)" />
    <g stroke="currentColor" strokeOpacity=".33">
      <circle cx="240" cy="156" r="120" />
      <circle cx="240" cy="156" r="96" strokeDasharray="2 5" />
      <path d="M48 24h12m-6-6v12m348-6h12m-6-6v12M48 288h12m-6-6v12m348-6h12m-6-6v12" />
    </g>
    <path d="M48 240h366M132 288V19m-5 8 5-8 5 8m269 208 8 5-8 5" stroke="currentColor" strokeOpacity=".65" />
    <path d="M84 65Q231 383 378 65" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
    <path d="M329 240V154H132" stroke="currentColor" strokeOpacity=".65" strokeDasharray="4 5" />
    <circle cx="329" cy="154" r="12" stroke="currentColor" strokeOpacity=".55" />
    <circle cx="329" cy="154" r="4.5" fill="currentColor" />
    <g fill="currentColor" fontFamily="Cambria Math, Georgia, serif" fontStyle="italic">
      <text x="191" y="113" fontSize="34">y = f(x)</text>
      <text x="424" y="247" fontSize="18">x</text>
      <text x="111" y="26" fontSize="18">y</text>
      <text x="117" y="259" fontSize="15">0</text>
    </g>
  </svg>;
}
