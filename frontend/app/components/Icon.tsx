import type { CSSProperties } from "react";

const paths = {
  overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  book: "M12 6c-3-2-6-2-9-1v15c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1Zm0 0v15",
  history: "M3 11a9 9 0 1 1 2.6 7M3 4v7h7 M12 7v5l3 2",
  chart: "M4 3v17h17 M8 15v-4 M13 15V7 M18 15V5",
  arrow: "M4 12h16M14 6l6 6-6 6",
  back: "M19 12H5M11 6l-6 6 6 6",
  down: "M12 4v16M6 14l6 6 6-6",
  chevron: "m6 9 6 6 6-6",
  check: "m5 12 4 4L19 6",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14ZM21 21l-4.3-4.3",
  info: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 11v6M12 7h.01",
  plus: "M12 5v14M5 12h14",
  menu: "M4 6h16M4 12h16M4 18h16",
  close: "M6 6l12 12M18 6 6 18",
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z",
  key: "M8 11a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM11 12l9-9M17 6l3 3",
  lock: "M4 11h16v10H4zM8 11V7a4 4 0 0 1 8 0v4",
  unlock: "M4 11h16v10H4zM8 11V7a4 4 0 0 1 7.5-2",
  target: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 5a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z",
} as const;
export type IconName = keyof typeof paths | "more";
export function Icon({ name, size = 18, style }: { name: IconName; size?: number; style?: CSSProperties }) {
  if (name === "more") return <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false" style={style}><circle cx="5" cy="12" r="1.6" /><circle cx="12" cy="12" r="1.6" /><circle cx="19" cy="12" r="1.6" /></svg>;
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" style={style}><path d={paths[name]} /></svg>;
}
