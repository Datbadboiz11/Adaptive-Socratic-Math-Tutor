import { TeacherDashboard } from "../components/TeacherDashboard";
import { requireAccount } from "../lib/account";

export const dynamic = "force-dynamic";
export const metadata = { title: "Lớp học · Mở" };

export default async function TeacherPage() {
  const account = await requireAccount("teacher");
  return <TeacherDashboard account={account} />;
}
