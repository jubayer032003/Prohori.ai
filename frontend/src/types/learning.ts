export interface CorrectionRecord {
  id: string;
  incident_id: string;
  service: string;
  actor: string;
  corrected_at: string;
  original_proposal: string | null;
  corrected_candidate_id: string | null;
  mechanism: string;
  target_object: { kind: string; namespace: string; name: string; service: string } | null;
  fields: Array<{ path: string[]; operation: string; before: unknown; after: unknown }>;
  evidence_ids: string[];
  rationale: string;
  decision?: string;
  eligibility?: string;
  eligibility_reasons?: string[];
  knowledge_id?: string | null;
  provenance?: string;
}

export interface LearningAdvisory {
  correction_id: string;
  incident_id: string;
  service: string;
  mechanism: string;
  target_object: { kind: string; namespace: string; name: string; service: string } | null;
  corroborated_by_current_candidates: boolean;
  advisory: boolean;
  note: string;
  corrected_at: string;
  knowledge_id?: string | null;
  version?: number | null;
  applicability?: string;
  matching_features?: string[];
}

export interface CalibrationSummary {
  total_investigations: number;
  reviewed_count: number;
  confirmed_count: number;
  corrected_count: number;
  rejected_count: number;
  abstained_count: number;
  evidence_path_complete_count: number;
  evidence_path_completeness_rate: number | null;
  correction_records_count: number;
  advisories_retrieved_count: number;
  model_retraining: boolean;
  note: string;
  eligible_knowledge_count?: number;
  ineligible_knowledge_count?: number;
  knowledge_retrievals_count?: number;
  knowledge_applied_count?: number;
  knowledge_rejected_count?: number;
  evaluated_predictions_count?: number;
  correct_predictions_count?: number;
  attribution_precision?: number | null;
  abstention_rate?: number | null;
}

export interface OperationalKnowledge {
  id: string;
  knowledge_key: string;
  version: number;
  knowledge_kind: string;
  source_incident_id: string;
  source_investigation_id: string;
  source_correction_id: string;
  mechanism: string;
  resource_kind: string | null;
  field_paths: string[];
  response_flags: string[];
  reporter_direction: string | null;
  dependency_relationship: string | null;
  metric_patterns: string[];
  log_patterns: string[];
  trace_patterns: string[];
  change_sources: string[];
  expected_effect: string;
  known_counter_evidence: string[];
  applicability_conditions: string[];
  limitations: string[];
  eligibility: string;
  supersedes_id: string | null;
  created_at: string;
  last_validated_at: string;
  provenance: string;
  source_evidence_ids: string[];
  service_context: string;
  advisory_only: boolean;
}

export interface LearningRetrieval {
  id: string;
  incident_id: string;
  investigation_id: string;
  knowledge_id: string;
  knowledge_version: number;
  outcome: string;
  retrieved_at: string;
  trace_id: string | null;
  knowledge_key?: string;
  knowledge_kind?: string;
  mechanism?: string;
  source_incident_id?: string;
  applicability?: string;
  matching_features?: string[];
  nonmatching_features?: string[];
  missing_current_evidence?: string[];
  historical_evidence_refs?: string[];
  known_limitations?: string[];
  retrieval_reason?: string;
  retrieval_score?: number;
  ordering_changed?: boolean;
  corroborated_by_current_candidates?: boolean;
  rejected_by_current_evidence?: boolean;
  provenance?: string;
  advisory_only?: boolean;
}

export interface KnowledgeDetail extends OperationalKnowledge {
  versions: OperationalKnowledge[];
  retrievals: LearningRetrieval[];
}

export interface LearningEvaluation {
  id: string;
  dataset_version: string;
  dataset_provenance: string;
  status: string;
  created_at: string;
  completed_at: string;
  trace_id: string | null;
  summary: {
    total_cases: number;
    reviewed_cases: number;
    ground_truth_cases: number;
    exact_predictions: number;
    correct_predictions: number;
    incorrect_predictions: number;
    abstentions: number;
    appropriate_abstentions: number;
    inappropriate_abstentions: number;
    unsupported_exact_attempts: number;
    unreviewed_predictions: number;
    incomplete_evaluations: number;
    attribution_precision: number | null;
    precision_status: string;
    abstention_rate: number | null;
    correct_abstention_rate: number | null;
    non_abstained_accuracy: number | null;
    coverage: number | null;
    unsupported_attribution_rate: number | null;
    evidence_path_complete_count: number;
    evidence_path_partial_count: number;
    evidence_path_missing_count: number;
    evidence_path_completeness_rate: number | null;
    confidence_evaluation: {
      representation: string;
      calibrated_probabilities_available: boolean;
      brier_score: number | null;
      expected_calibration_error: number | null;
      sample_size: number;
      limitation: string;
      bands: Array<{
        band: string;
        sample_size: number;
        correct_count: number;
        observed_accuracy: number | null;
      }>;
    };
    before_after_comparison?: {
      baseline_case_id: string;
      baseline_outcome: string;
      baseline_order: string[];
      post_correction_case_id: string;
      post_correction_outcome: string | null;
      post_correction_order: string[];
      knowledge_retrieved: boolean;
      ordering_changed: boolean;
      correct_after_learning: boolean;
    };
    dataset_provenance?: string;
    note?: string;
    model_retraining: boolean;
  };
  cases: Array<{
    case_id: string;
    title: string;
    category: string;
    service: string;
    expected_mechanism: string | null;
    expected_target: string | null;
    sufficient_evidence: boolean;
    predicted_mechanism: string | null;
    predicted_target: string | null;
    abstained: boolean;
    supported: boolean;
    top_score: number;
    evidence_path_status: string;
    missing_evidence_components: string[];
    knowledge_retrieved_count: number;
    knowledge_outcomes: Array<{ id: string; applicability: string }>;
  }>;
}

export interface LearningMetrics {
  corrections_recorded: number;
  corrections_validated: number;
  knowledge_eligible: number;
  knowledge_ineligible: number;
  knowledge_superseded: number;
  knowledge_invalidated: number;
  knowledge_retrievals: number;
  knowledge_applied: number;
  knowledge_rejected_contradiction: number;
  knowledge_rejected_missing_evidence: number;
  evaluations_completed: number;
  reviewed_count: number;
  evidence_path_completeness_rate: number | null;
  attribution_precision: number | null;
  abstention_rate: number | null;
  model_retraining: boolean;
}

export interface PostIncidentReview {
  incident_id: string;
  service: string;
  severity: string;
  status: string;
  generated_at: string;
  model_retraining: boolean;
  provenance: string;
  timeline_summary: {
    detected_at?: string;
    condition?: string;
    error_budget_consumed?: string | null;
    investigation_status?: string;
    safety_status?: string;
    remediation_status?: string;
  };
  attribution_summary: {
    initial_proposal?: string | null;
    decision_reason?: string | null;
    review_count: number;
    latest_review?: Record<string, unknown> | null;
    candidates_count: number;
  };
  evidence_path_validity: {
    status: string;
    components: Record<string, boolean>;
    missing_components: string[];
  };
  learning_context: {
    historical_retrievals_count: number;
    historical_retrievals: LearningRetrieval[];
    knowledge_created_count: number;
    knowledge_created: OperationalKnowledge[];
    note: string;
  };
}
