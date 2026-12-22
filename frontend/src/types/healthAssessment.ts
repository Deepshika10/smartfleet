import type {
  AbnormalFlag,
  DegradationInfo,
  HealthIndicator,
} from './api';

export interface HealthAssessmentHealthBlock {
  available?: boolean;
  health_status?: string | null;
  health_score?: number | null;
  confidence?: string | null;
  status?: string;
  data_sufficiency?: Record<string, unknown>;
  health_indicators?: HealthIndicator[];
  abnormal_flags?: AbnormalFlag[];
  quality_flags?: string[];
  reasons?: string[];
  explanation?: Record<string, unknown>;
  assumptions?: string[];
}

export interface HealthAssessmentPredictionBlock {
  available?: boolean;
  value?: number | null;
  unit?: string | null;
  interval?: {
    lower?: number | null;
    upper?: number | null;
    level?: number | null;
    method?: string | null;
    valid_samples?: number | null;
  } | null;
  reasons?: string[];
  quality_flags?: string[];
  model?: Record<string, unknown>;
  [key: string]: unknown;
}

/**
 * Response from ``POST /health-assessment/{vehicle_id}/{component_id}``.
 *
 * Non-Brake components use ``predicted_rul`` + ``predicted_rul_unit``; legacy
 * Brake Pad responses use ``predicted_rul_days`` + ``uncertainty_days``.
 * Every score/interval is nullable so insufficient data is never shown as zero.
 */
export interface HealthAssessmentResult {
  vehicle_id: number;
  component_id: number;
  component_type?: string;
  health_status: string | null;
  urgency?: string | null;
  confidence?: string | null;
  predicted_rul?: number | null;
  predicted_rul_unit?: string | null;
  predicted_rul_days?: number | null;
  uncertainty?: number | null;
  uncertainty_days?: number | null;
  uncertainty_source?: string | null;
  rul_interval?: { lower: number | null; upper: number | null } | null;
  failure_probability?: number | null;
  risk_level?: string | null;
  survival_score_30d?: number | null;
  digital_twin?: {
    present?: boolean;
    health_score?: number | null;
    status?: string | null;
    degradation_rate?: number | null;
    degradation?: DegradationInfo;
  } | null;
  health?: HealthAssessmentHealthBlock | null;
  prediction?: HealthAssessmentPredictionBlock | null;
  degradation?: DegradationInfo | null;
  health_indicators?: HealthIndicator[];
  abnormal_flags?: AbnormalFlag[];
  data_sufficiency?: Record<string, unknown>;
  quality_flags?: string[];
  explanation?: Record<string, unknown>;
  assumptions?: string[];
  data_provenance?: string | null;
  context_status?: string | null;
  health_context?: Record<string, unknown> | null;
  summary?: string;
  data_gaps?: string[];
  conflicts?: string[];
  conflict_flags?: string[] | null;
  shap?: Record<string, unknown> | null;
  assessment_id?: number;
  created_at?: string | null;
}

/** Persisted Health Assessment row (``GET /health-assessments/{v}/{c}``). */
export interface PersistedHealthAssessment {
  id: number;
  vehicle_id: number;
  component_id: number;
  health_status: string;
  urgency: string;
  confidence: string | null;
  predicted_rul: number | null;
  predicted_rul_unit: string | null;
  uncertainty: number | null;
  lower_bound: number | null;
  upper_bound: number | null;
  failure_probability: number | null;
  risk_level: string | null;
  digital_twin_health_score: number | null;
  digital_twin_status: string | null;
  health_context: string | null;
  summary: string;
  data_gaps: string | null;
  conflict_flags: string | null;
  created_at: string | null;
}

/** Human-readable RUL unit label for UI copy. */
export function rulUnitLabel(unit: string | null | undefined): string {
  switch (unit) {
    case 'days':
      return 'days';
    case 'km':
      return 'km';
    case 'engine_hours':
      return 'engine hours';
    case 'charge_cycles':
      return 'charge cycles';
    case null:
    case undefined:
    case '':
      return 'units';
    default:
      return unit.replace(/_/g, ' ');
  }
}
