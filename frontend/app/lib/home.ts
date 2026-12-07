import type { AccountView } from "./api-types";

export function homeFor(account: Pick<AccountView, "must_change_password" | "role">) {
  if (account.must_change_password) return "/account";
  return account.role === "teacher" ? "/teacher" : "/";
}
