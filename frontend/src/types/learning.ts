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
}
