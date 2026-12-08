import Workspace from "./workspace";
import { backendUrl, requireAccount } from "./lib/account";

export const dynamic = "force-dynamic";
export default async function Home() {
  const account = await requireAccount("student");
  let ready = false;
  try {
    const response = await fetch(`${backendUrl()}/health/ready`, { cache: "no-store", signal: AbortSignal.timeout(5000) });
    ready = response.ok;
  } catch { /* Workspace presents recoverable errors. */ }
  return <Workspace initialReady={ready} account={account} />;
}
