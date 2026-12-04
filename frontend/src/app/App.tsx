import { AppShell } from "../layouts/AppShell";
import { Overview } from "../pages/Overview";
import { Reliability } from "../pages/Reliability";
import { Investigation } from "../pages/Investigation";
import { Agent } from "../pages/Agent";
import { Safety } from "../pages/Safety";
import { Platform } from "../pages/Platform";
import { Remediation } from "../pages/Remediation";

export function App() {
  return <AppShell><Overview /><div className="mt-10"><Reliability /></div><Investigation /><Agent /><Safety /><Remediation /><Platform /></AppShell>;
}
