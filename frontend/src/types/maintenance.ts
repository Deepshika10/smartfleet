export type MaintenanceStatus = 'PENDING' | 'APPROVED' | 'COMPLETED' | 'CANCELLED';

export interface MaintenanceRecommendation {
  recommendation_id: number;
  run_id: string;
  rank_position: number | null;
  vehicle_id: number;
  vehicle_identifier: string;
  component_id: number;
  component_serial_number: string | null;
  component_type: string | null;
  assessment_id: number | null;
  health_status: string | null;
  predicted_rul_days: number | null;
  failure_probability: number | null;
  uncertainty_days: number | null;
  digital_twin: {
    health_score: number | null;
    status: string | null;
  };
  priority: string;
  priority_rank: number;
  recommended_action: string;
  maintenance_window: string;
  window_upper_days: number | null;
  confidence: string | null;
  reasoning: string;
  evidence: string[];
  data_gaps: string[];
  conflicts: string[];
  flags: string[];
  stale_assessment: boolean;
  stale_reason: string | null;
  freshness_seconds: number | null;
  disclaimer: string;
  status: MaintenanceStatus;
  status_updated_at: string | null;
  created_at: string;
}

export interface MaintenanceRun {
  run_id: string;
  generated_at: string;
  stale_seconds: number;
  grace_seconds: number;
  summary: Record<string, number>;
  recommendations: MaintenanceRecommendation[];
  skipped: unknown[];
}

export interface MaintenanceStatusUpdate {
  status: MaintenanceStatus;
}