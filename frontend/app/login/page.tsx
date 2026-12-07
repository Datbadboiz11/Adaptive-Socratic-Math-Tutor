import { redirect } from "next/navigation";
import { LoginForm } from "../components/AccountForms";
import { currentAccount } from "../lib/account";
import { homeFor } from "../lib/home";

export const dynamic = "force-dynamic";
export const metadata = { title: "Đăng nhập · Mở" };

export default async function LoginPage() {
  const account = await currentAccount();
  if (account) redirect(homeFor(account));
  return <LoginForm />;
}
