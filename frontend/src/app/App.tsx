import { AppShell } from "../layouts/AppShell";
import { Overview } from "../pages/Overview";
import { Reliability } from "../pages/Reliability";

export function App() {
  return <AppShell><Overview /><div className="mt-10"><Reliability /></div></AppShell>;
}
