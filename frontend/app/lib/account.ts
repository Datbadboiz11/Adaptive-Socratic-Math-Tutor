import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { AccountView } from "./api-types";
import { homeFor } from "./home";

export const backendUrl = () => process.env.BACKEND_URL || "http://127.0.0.1:8000";

export async function currentAccount(): Promise<AccountView | null> {
  const token = (await cookies()).get("mo_session")?.value;
  if (!token) return null;
  try {
    const response = await fetch(`${backendUrl()}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${token}` }, cache: "no-store", signal: AbortSignal.timeout(5000),
    });
    return response.ok ? await response.json() : null;
  } catch { return null; }
}

export async function requireAccount(role: AccountView["role"]) {
  const account = await currentAccount();
  if (!account) redirect("/login");
  if (account.must_change_password || account.role !== role) redirect(homeFor(account));
  return account;
}
