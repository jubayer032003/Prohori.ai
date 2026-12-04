import {
  Activity,
  Boxes,
  AlertTriangle,
  Bot,
  CheckSquare,
  Cpu,
  FileSearch,
  FlaskConical,
  Gauge,
  GitBranch,
  GraduationCap,
  History,
  LayoutDashboard,
  Network,
  Server,
  Settings as SettingsIcon,
  ShieldCheck,
  Wrench,
} from "lucide-react";

export type NavKey =
  | "overview"
  | "applications"
  | "scenario-lab"
  | "incidents"
  | "topology"
  | "reliability"
  | "evidence"
  | "investigations"
  | "agent"
  | "traces"
  | "safety"
  | "approvals"
  | "remediation"
  | "verification"
  | "platform"
  | "audit"
  | "learning"
  | "settings";

export interface NavDefinition {
  key: NavKey;
  label: string;
  group: "WORKSPACE" | "INTELLIGENCE" | "OPERATIONS" | "SYSTEM";
  icon: React.ComponentType<{ className?: string }>;
}

export const NAV_DEFINITIONS: NavDefinition[] = [
  { key: "overview", label: "Overview", group: "WORKSPACE", icon: LayoutDashboard },
  { key: "applications", label: "Customer Applications", group: "WORKSPACE", icon: Boxes },
  { key: "scenario-lab", label: "Scenario Lab", group: "WORKSPACE", icon: FlaskConical },
  { key: "incidents", label: "Incidents", group: "WORKSPACE", icon: AlertTriangle },
  { key: "topology", label: "Service Topology", group: "WORKSPACE", icon: Network },
  { key: "reliability", label: "Reliability", group: "WORKSPACE", icon: Gauge },
  { key: "evidence", label: "Evidence Explorer", group: "INTELLIGENCE", icon: FileSearch },
  { key: "investigations", label: "AI Investigations", group: "INTELLIGENCE", icon: Cpu },
  { key: "agent", label: "Agent Observatory", group: "INTELLIGENCE", icon: Bot },
  { key: "traces", label: "Distributed Traces", group: "INTELLIGENCE", icon: GitBranch },
  { key: "safety", label: "Safety & Governance", group: "OPERATIONS", icon: ShieldCheck },
  { key: "approvals", label: "Approval Inbox", group: "OPERATIONS", icon: CheckSquare },
  { key: "remediation", label: "Remediation", group: "OPERATIONS", icon: Wrench },
  { key: "verification", label: "Recovery Verification", group: "OPERATIONS", icon: Activity },
  { key: "platform", label: "Platform Health", group: "SYSTEM", icon: Server },
  { key: "audit", label: "Audit History", group: "SYSTEM", icon: History },
  { key: "learning", label: "Learning & Calibration", group: "SYSTEM", icon: GraduationCap },
  { key: "settings", label: "Settings", group: "SYSTEM", icon: SettingsIcon },
];
