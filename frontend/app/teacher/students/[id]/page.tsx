import { StudentDetail } from "../../../components/StudentDetail";
import { requireAccount } from "../../../lib/account";

export const dynamic = "force-dynamic";
export const metadata = { title: "Học sinh · Mở" };

export default async function StudentPage(props: { params: Promise<{ id: string }> }) {
  const account = await requireAccount("teacher");
  const { id } = await props.params;
  return <StudentDetail account={account} accountId={id} />;
}
