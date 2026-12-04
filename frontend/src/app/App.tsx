import { useEffect, useState } from "react";
import { OperatorAuthProvider } from "../context/OperatorAuth";
import { AppShell, type NavKey } from "../layouts/AppShell";
import { Agent } from "../pages/Agent";
import { Incidents } from "../pages/Incidents";
import { Investigation } from "../pages/Investigation";
import { Overview } from "../pages/Overview";
import { Platform } from "../pages/Platform";
import { Reliability } from "../pages/Reliability";
import { Remediation } from "../pages/Remediation";
import { Safety } from "../pages/Safety";
import { ScenarioLab } from "../pages/ScenarioLab";
import { ScenarioRunDetail } from "../pages/ScenarioRunDetail";
import { Settings } from "../pages/Settings";

interface RouteState {
  nav: NavKey;
  runId: string | null;
}

function parseHash(hash: string): RouteState {
  const clean = hash.replace(/^#\/?/, "");
  if (clean.startsWith("scenario-lab/run/")) {
    const runId = decodeURIComponent(clean.slice("scenario-lab/run/".length));
    return { nav: "scenario-lab", runId: runId || null };
  }
  const map: Record<string, NavKey> = {
    "": "overview",
    overview: "overview",
    "scenario-lab": "scenario-lab",
    incidents: "incidents",
    reliability: "reliability",
    investigation: "investigation",
    investigations: "investigation",
    agent: "investigation",
    safety: "safety",
    remediation: "remediation",
    platform: "platform",
    settings: "settings",
  };
  return { nav: map[clean] ?? "overview", runId: null };
}

export function App() {
  const [route, setRoute] = useState<RouteState>(() => parseHash(window.location.hash));

  useEffect(() => {
    const onHash = () => setRoute(parseHash(window.location.hash));
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  function navigate(nav: NavKey) {
    window.location.hash = `#${nav}`;
    setRoute({ nav, runId: null });
  }

  function openRun(runId: string) {
    window.location.hash = `#scenario-lab/run/${encodeURIComponent(runId)}`;
    setRoute({ nav: "scenario-lab", runId });
  }

  function openIncident(incidentId: string) {
    const url = new URL(window.location.href);
    url.searchParams.set("incident", incidentId);
    url.hash = "#investigation";
    window.history.pushState(null, "", url.toString());
    setRoute({ nav: "investigation", runId: null });
  }

  return (
    <OperatorAuthProvider>
      <AppShell activeNav={route.nav} onNavigate={navigate}>
        {route.nav === "overview" && (
          <Overview onOpenScenarioLab={() => navigate("scenario-lab")} onOpenRun={openRun} />
        )}
        {route.nav === "scenario-lab" &&
          (route.runId ? (
            <ScenarioRunDetail
              runId={route.runId}
              onBack={() => navigate("scenario-lab")}
              onOpenRun={openRun}
            />
          ) : (
            <ScenarioLab onOpenRun={openRun} />
          ))}
        {route.nav === "incidents" && <Incidents onOpenIncident={openIncident} />}
        {route.nav === "reliability" && <Reliability />}
        {route.nav === "investigation" && (
          <div className="space-y-8">
            <Investigation />
            <Agent />
          </div>
        )}
        {route.nav === "safety" && <Safety />}
        {route.nav === "remediation" && <Remediation />}
        {route.nav === "platform" && <Platform />}
        {route.nav === "settings" && <Settings />}
      </AppShell>
    </OperatorAuthProvider>
  );
}
