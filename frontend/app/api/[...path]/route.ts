import { NextRequest, NextResponse } from "next/server";

const UUID = "[0-9a-fA-F-]{36}";
const allowed = new RegExp(`^(demo/(profiles|login)|me|topics|progress|sessions(/${UUID}(/(draft|turns|pause|resume|next|finish|report))?)?`
  + `|auth/(login|logout|me|password)|teacher/(overview|username-suggestions|students(/${UUID}(/(progress|sessions|reset-password|status|sessions/${UUID}/report))?)?))$`);
const SESSION_COOKIE = "mo_session";
const DEMO_COOKIE = "mo_demo";

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const target = path.join("/");
  if (!allowed.test(target)) return NextResponse.json({ message: "Không tìm thấy API." }, { status: 404 });
  try {
  if (request.method !== "GET") {
    const origin = request.headers.get("origin");
    if (!origin || !URL.canParse(origin) || new URL(origin).host !== request.headers.get("host")) return NextResponse.json({ message: "Yêu cầu khác nguồn bị từ chối." }, { status: 403 });
  }
    const token = request.cookies.get(SESSION_COOKIE)?.value || request.cookies.get(DEMO_COOKIE)?.value;
    const body = request.method === "GET" ? undefined : await request.text();
    if (body && body.length > 20000) return NextResponse.json({ message: "Nội dung quá dài." }, { status: 413 });
    const response = await fetch(`${process.env.BACKEND_URL || "http://127.0.0.1:8000"}/api/v1/${target}`, {
      method: request.method, headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body, cache: "no-store", signal: AbortSignal.timeout(30000),
    });
    const data = await response.json();
    const cookie = { httpOnly: true, sameSite: "strict" as const, secure: request.nextUrl.protocol === "https:", path: "/", maxAge: 86400 };
    if (target === "demo/login" && response.ok) {
      const output = NextResponse.json({ profile: data.profile, mode: data.mode });
      output.cookies.set(DEMO_COOKIE, data.access_token, cookie);
      output.headers.set("Cache-Control", "no-store");
      return output;
    }
    if (target === "auth/login" && response.ok) {
      const output = NextResponse.json({ account: data.account }, { headers: { "Cache-Control": "no-store" } });
      output.cookies.set(SESSION_COOKIE, data.access_token, cookie);
      output.cookies.delete(DEMO_COOKIE);
      return output;
    }
    const output = NextResponse.json(data, { status: response.status, headers: { "Cache-Control": "no-store" } });
    if (target === "auth/logout") output.cookies.delete(SESSION_COOKIE);
    return output;
  } catch {
    return NextResponse.json({ code: "network_unavailable", message: "Chưa nhận được phản hồi. Giữ bài làm và thử lại yêu cầu.", retryable: true }, { status: 503 });
  }
}
export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
