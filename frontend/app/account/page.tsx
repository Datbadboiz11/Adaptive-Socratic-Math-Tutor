import { redirect } from "next/navigation";
import { ChangePasswordForm } from "../components/AccountForms";
import { currentAccount } from "../lib/account";

export const dynamic = "force-dynamic";
export const metadata = { title: "Mật khẩu · Mở" };

export default async function AccountPage() {
  const account = await currentAccount();
  if (!account) redirect("/login");
  return <ChangePasswordForm account={account} />;
}
