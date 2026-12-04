import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { ToastProvider } from "../components/ui/Toast";
import { OperatorAuthProvider } from "../context/OperatorAuth";
import { ThemeProvider } from "../context/ThemeContext";
import { IncidentWorkspace } from "../pages/IncidentWorkspace";
import { Learning } from "../pages/Learning";

function renderPage(ui: ReactElement, token?: string) {
  window.sessionStorage.clear();
  if (token) window.sessionStorage.setItem("prohori_operator_token", token);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <ThemeProvider>
      <QueryClientProvider client={qc}>
        <ToastProvider>
          <OperatorAuthProvider>{ui}</OperatorAuthProvider>
        </ToastProvider>
      </QueryClientProvider>
    </ThemeProvider>,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Phase 10 Learning Workspace & Incident Knowledge Separation", () => {
  it("displays explicit undefined precision, knowledge drawer, feedback, and honest no-retraining note", async () => {
    vi.spyOn(api, "learningSummary").mockResolvedValue({
      total_investigations: 3,
      reviewed_count: 1,
      confirmed_count: 0,
      corrected_count: 1,
      rejected_count: 0,
      abstained_count: 1,
      evidence_path_complete_count: 2,
      evidence_path_completeness_rate: 0.6667,
      correction_records_count: 1,
      advisories_retrieved_count: 1,
      model_retraining: false,
      note: "Advisory historical retrieval; no model retraining performed.",
      eligible_knowledge_count: 1,
      attribution_precision: null,
      abstention_rate: null,
    });
    vi.spyOn(api, "learningMetrics").mockResolvedValue({
      corrections_recorded: 1,
      corrections_validated: 1,
      knowledge_eligible: 1,
      knowledge_ineligible: 0,
      knowledge_superseded: 0,
      knowledge_invalidated: 0,
      knowledge_retrievals: 1,
      knowledge_applied: 1,
      knowledge_rejected_contradiction: 0,
      knowledge_rejected_missing_evidence: 0,
      evaluations_completed: 0,
      reviewed_count: 1,
      evidence_path_completeness_rate: 0.6667,
      attribution_precision: null,
      abstention_rate: null,
      model_retraining: false,
    });
    vi.spyOn(api, "learningCorrections").mockResolvedValue([
      {
        id: "corr-1",
        incident_id: "inc-orig",
        service: "payments-api",
        actor: "demo-operator",
        corrected_at: "2026-12-05T00:00:00+00:00",
        original_proposal: "cand-0",
        corrected_candidate_id: "cand-1",
        mechanism: "pending_request_overflow",
        target_object: null,
        fields: [],
        evidence_ids: ["ev-1", "ev-2", "ev-3"],
        rationale: "Confirmed DestinationRule overflow.",
        decision: "CORRECTED",
        eligibility: "ELIGIBLE",
        knowledge_id: "know-1",
      },
    ]);
    vi.spyOn(api, "learningKnowledge").mockResolvedValue({
      count: 1,
      items: [
        {
          id: "know-1",
          knowledge_key: "pending_request_overflow:DestinationRule:CORRECTED",
          version: 1,
          knowledge_kind: "causal_mechanism",
          source_incident_id: "inc-orig",
          source_investigation_id: "inv-orig",
          source_correction_id: "corr-1",
          mechanism: "pending_request_overflow",
          resource_kind: "DestinationRule",
          field_paths: ["spec.trafficPolicy.connectionPool.http.http1MaxPendingRequests"],
          response_flags: ["UO"],
          reporter_direction: "source",
          dependency_relationship: "caller->upstream",
          metric_patterns: ["upstream_rq_pending_overflow"],
          log_patterns: ["status=503,flag=UO,reporter=source"],
          trace_patterns: ["CLIENT:503"],
          change_sources: ["git"],
          expected_effect: "Verify DestinationRule overflow fields.",
          known_counter_evidence: ["Check DB saturation"],
          applicability_conditions: ["Requires metric+log+trace"],
          limitations: ["Advisory only"],
          eligibility: "ELIGIBLE",
          supersedes_id: null,
          created_at: "2026-12-05T00:00:00+00:00",
          last_validated_at: "2026-12-05T00:00:00+00:00",
          provenance: "specification-derived",
          source_evidence_ids: ["ev-1", "ev-2", "ev-3"],
          service_context: "payments-api",
          advisory_only: true,
        },
      ],
    });
    vi.spyOn(api, "learningRetrievals").mockResolvedValue({ count: 0, items: [] });
    vi.spyOn(api, "learningEvaluations").mockResolvedValue({ count: 0, items: [] });

    renderPage(<Learning onOpenIncident={vi.fn()} onOpenTrace={vi.fn()} />);

    await waitFor(() => expect(screen.getByText(/Undefined \(0 evaluated\)/i)).toBeInTheDocument());
    expect(screen.getByText(/model_retraining=false/i)).toBeInTheDocument();
    expect(screen.getByText(/Verify DestinationRule overflow fields/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Human Feedback History/i }));
    await waitFor(() => expect(screen.getByText(/Confirmed DestinationRule overflow/i)).toBeInTheDocument());
  });

  it("clearly distinguishes historical advisory knowledge from current evidence inside IncidentWorkspace", async () => {
    vi.spyOn(api, "incident").mockResolvedValue({
      id: "inc-cur-9",
      severity: "SEV-1",
      service: "checkout-api",
      status: "ATTRIBUTING",
      condition: "availability_burn",
      attribution: "proposed",
      detected_at: "2026-12-05T00:00:00+00:00",
      evaluation_id: "eval-9",
    });
    vi.spyOn(api, "investigations").mockResolvedValue([]);
    vi.spyOn(api, "evaluation").mockRejectedValue(new Error("skip"));
    vi.spyOn(api, "safetyEvaluations").mockResolvedValue([]);
    vi.spyOn(api, "remediationSagas").mockResolvedValue([]);
    vi.spyOn(api, "agentSessions").mockResolvedValue([]);
    vi.spyOn(api, "agentStatus").mockResolvedValue({
      controls: { version: 1, actor: "demo", stopped: false, autonomy: "L0", changed_at: "", effective_autonomy: "L0" },
      providers: {
        primary: { provider: "rules", model: null, status: "available" },
        last_observed: null,
        fallback: null,
        rate_limit: null,
      },
      automatic_severities: [],
    });
    vi.spyOn(api, "auditEvents").mockResolvedValue({ items: [] });
    vi.spyOn(api, "learningRetrievals").mockResolvedValue({
      count: 1,
      items: [
        {
          id: "ret-1",
          incident_id: "inc-cur-9",
          investigation_id: "inv-cur-9",
          knowledge_id: "know-1",
          knowledge_version: 1,
          outcome: "applied",
          retrieved_at: "2026-12-05T00:01:00+00:00",
          trace_id: "0123456789abcdef0123456789abcdef",
          mechanism: "pending_request_overflow",
          source_incident_id: "inc-prev-1",
          retrieval_reason: "Matched mechanism:pending_request_overflow (advisory context only).",
          matching_features: ["mechanism:pending_request_overflow"],
          ordering_changed: true,
        },
      ],
    });
    vi.spyOn(api, "postIncidentReview").mockResolvedValue({
      incident_id: "inc-cur-9",
      service: "checkout-api",
      severity: "SEV-1",
      status: "ATTRIBUTING",
      generated_at: "2026-12-05T00:02:00+00:00",
      model_retraining: false,
      provenance: "specification-derived",
      timeline_summary: {},
      attribution_summary: { review_count: 0, candidates_count: 0 },
      evidence_path_validity: { status: "partial", components: {}, missing_components: ["current_trace"] },
      learning_context: {
        historical_retrievals_count: 1,
        historical_retrievals: [],
        knowledge_created_count: 0,
        knowledge_created: [],
        note: "Advisory only.",
      },
    });

    renderPage(
      <IncidentWorkspace
        incidentId="inc-cur-9"
        onBack={vi.fn()}
        onNavigate={vi.fn()}
        onOpenTrace={vi.fn()}
      />,
    );

    await waitFor(() =>
      expect(screen.getByText(/Historical Operational Knowledge \(1 retrieved\)/i)).toBeInTheDocument(),
    );
    expect(screen.getByText(/Historical Advisory/i)).toBeInTheDocument();
    expect(screen.getByText(/Historical Source Incident: inc-prev-1/i)).toBeInTheDocument();
    expect(screen.getByText(/R14 Post-Incident Review/i)).toBeInTheDocument();
  });
});
