import { Suspense, lazy, useEffect, useState } from "react";
import { SkeletonBlock } from "../components/ui/States";
import { ToastProvider } from "../components/ui/Toast";
import { OperatorAuthProvider } from "../context/OperatorAuth";
import { AppShell } from "../layouts/AppShell";
import type { NavKey } from "../layouts/nav";

const Overview = lazy(() => import("../pages/Overview").then((m) => ({ default: m.Overview })));
const Integrations = lazy(() =>
  import("../pages/Integrations").then((m) => ({ default: m.Integrations })),
);
const ScenarioLab = lazy(() => import("../pages/ScenarioLab").then((m) => ({ default: m.ScenarioLab })));
const ScenarioRunDetail = lazy(() =>
  import("../pages/ScenarioRunDetail").then((m) => ({ default: m.ScenarioRunDetail })),
);
const Incidents = lazy(() => import("../pages/Incidents").then((m) => ({ default: m.Incidents })));
const IncidentWorkspace = lazy(() =>
  import("../pages/IncidentWorkspace").then((m) => ({ default: m.IncidentWorkspace })),
);
const ServiceTopology = lazy(() =>
  import("../pages/ServiceTopology").then((m) => ({ default: m.ServiceTopology })),
);
const Reliability = lazy(() => import("../pages/Reliability").then((m) => ({ default: m.Reliability })));
const EvidenceExplorer = lazy(() =>
  import("../pages/EvidenceExplorer").then((m) => ({ default: m.EvidenceExplorer })),
);
const Investigation = lazy(() =>
  import("../pages/Investigation").then((m) => ({ default: m.Investigation })),
);
const Agent = lazy(() => import("../pages/Agent").then((m) => ({ default: m.Agent })));
const DistributedTraces = lazy(() =>
  import("../pages/DistributedTraces").then((m) => ({ default: m.DistributedTraces })),
);
const Safety = lazy(() => import("../pages/Safety").then((m) => ({ default: m.Safety })));
const ApprovalInbox = lazy(() =>
  import("../pages/ApprovalInbox").then((m) => ({ default: m.ApprovalInbox })),
);
const Remediation = lazy(() => import("../pages/Remediation").then((m) => ({ default: m.Remediation })));
const RecoveryVerification = lazy(() =>
  import("../pages/RecoveryVerification").then((m) => ({ default: m.RecoveryVerification })),
);
const Platform = lazy(() => import("../pages/Platform").then((m) => ({ default: m.Platform })));
const AuditHistory = lazy(() => import("../pages/AuditHistory").then((m) => ({ default: m.AuditHistory })));
const Learning = lazy(() => import("../pages/Learning").then((m) => ({ default: m.Learning })));
const Settings = lazy(() => import("../pages/Settings").then((m) => ({ default: m.Settings })));

interface RouteState {
  nav: NavKey;
  runId: string | null;
  incidentId: string | null;
  traceId: string | null;
  serviceId?: string | null;
}

function parseHash(hash: string): RouteState {
  const clean = hash.replace(/^#\/?/, "");
  if (clean.startsWith("scenario-lab/run/")) {
    const runId = decodeURIComponent(clean.slice("scenario-lab/run/".length));
    return { nav: "scenario-lab", runId: runId || null, incidentId: null, traceId: null };
  }
  if (clean.startsWith("incidents/")) {
    const incidentId = decodeURIComponent(clean.slice("incidents/".length));
    return { nav: "incidents", runId: null, incidentId: incidentId || null, traceId: null };
  }
  if (clean.startsWith("traces/")) {
    const traceId = decodeURIComponent(clean.slice("traces/".length));
    return { nav: "traces", runId: null, incidentId: null, traceId: traceId || null };
  }
  const map: Record<string, NavKey> = {
    "": "overview",
    overview: "overview",
    integrations: "integrations",
    applications: "integrations",
    "scenario-lab": "scenario-lab",
    incidents: "incidents",
    topology: "topology",
    reliability: "reliability",
    evidence: "evidence",
    investigation: "investigations",
    investigations: "investigations",
    agent: "agent",
    traces: "traces",
    safety: "safety",
    approvals: "approvals",
    remediation: "remediation",
    verification: "verification",
    platform: "platform",
    audit: "audit",
    learning: "learning",
    settings: "settings",
  };
  return { nav: map[clean] ?? "overview", runId: null, incidentId: null, traceId: null };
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
    setRoute({ nav, runId: null, incidentId: null, traceId: null, serviceId: null });
  }

  function openServiceIn(nav: "reliability" | "evidence", serviceId: string) {
    window.location.hash = `#${nav}`;
    setRoute({ nav, runId: null, incidentId: null, traceId: null, serviceId });
  }

  function openRun(runId: string) {
    window.location.hash = `#scenario-lab/run/${encodeURIComponent(runId)}`;
    setRoute({ nav: "scenario-lab", runId, incidentId: null, traceId: null });
  }

  function openIncident(incidentId: string) {
    window.location.hash = `#incidents/${encodeURIComponent(incidentId)}`;
    setRoute({ nav: "incidents", runId: null, incidentId, traceId: null });
  }

  function openTrace(traceId: string) {
    window.location.hash = `#traces/${encodeURIComponent(traceId)}`;
    setRoute({ nav: "traces", runId: null, incidentId: null, traceId });
  }

  const breadcrumbEntity = route.runId ?? route.incidentId ?? route.traceId ?? null;

  return (
    <ToastProvider>
      <OperatorAuthProvider>
        <AppShell
          activeNav={route.nav}
          breadcrumbEntity={breadcrumbEntity}
          onNavigate={navigate}
          onOpenIncident={openIncident}
          onOpenTrace={openTrace}
        >
          <Suspense fallback={<SkeletonBlock rows={6} />}>
            {route.nav === "overview" && (
              <Overview
                onNavigate={navigate}
                onOpenRun={openRun}
                onOpenIncident={openIncident}
              />
            )}
            {route.nav === "integrations" && (
              <Integrations
                onNavigate={navigate}
                onOpenReliability={(svc) => openServiceIn("reliability", svc)}
                onOpenEvidence={(svc) => openServiceIn("evidence", svc)}
              />
            )}
            {route.nav === "scenario-lab" &&
              (route.runId ? (
                <ScenarioRunDetail
                  runId={route.runId}
                  onBack={() => navigate("scenario-lab")}
                  onOpenRun={openRun}
                  onOpenIncident={openIncident}
                  onOpenTrace={openTrace}
                />
              ) : (
                <ScenarioLab onOpenRun={openRun} onOpenIncident={openIncident} />
              ))}
            {route.nav === "incidents" &&
              (route.incidentId ? (
                <IncidentWorkspace
                  incidentId={route.incidentId}
                  onBack={() => navigate("incidents")}
                  onNavigate={navigate}
                  onOpenTrace={openTrace}
                />
              ) : (
                <Incidents onOpenIncident={openIncident} />
              ))}
            {route.nav === "topology" && (
              <ServiceTopology onOpenIncident={openIncident} onNavigate={navigate} />
            )}
            {route.nav === "reliability" && (
              <Reliability
                initialServiceId={route.serviceId ?? undefined}
                onOpenIncident={openIncident}
                onOpenEvidence={() => navigate("evidence")}
              />
            )}
            {route.nav === "evidence" && (
              <EvidenceExplorer
                initialServiceId={route.serviceId ?? undefined}
                onOpenTrace={openTrace}
              />
            )}
            {route.nav === "investigations" && (
              <Investigation onOpenIncident={openIncident} onOpenTrace={openTrace} />
            )}
            {route.nav === "agent" && <Agent onOpenTrace={openTrace} />}
            {route.nav === "traces" && <DistributedTraces initialTraceId={route.traceId} />}
            {route.nav === "safety" && (
              <Safety
                onOpenIncident={openIncident}
                onOpenRemediation={() => navigate("remediation")}
              />
            )}
            {route.nav === "approvals" && <ApprovalInbox onOpenIncident={openIncident} />}
            {route.nav === "remediation" && (
              <Remediation onOpenIncident={openIncident} onOpenTrace={openTrace} />
            )}
            {route.nav === "verification" && (
              <RecoveryVerification onOpenIncident={openIncident} />
            )}
            {route.nav === "platform" && <Platform onOpenIncident={openIncident} />}
            {route.nav === "audit" && <AuditHistory onOpenIncident={openIncident} />}
            {route.nav === "learning" && (
              <Learning onOpenIncident={openIncident} onOpenTrace={openTrace} />
            )}
            {route.nav === "settings" && <Settings />}
          </Suspense>
        </AppShell>
      </OperatorAuthProvider>
    </ToastProvider>
  );
}
