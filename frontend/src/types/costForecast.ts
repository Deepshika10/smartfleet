export type CostScenario = 'optimistic' | 'expected' | 'conservative';

export interface HorizonSummary {
  horizon_days: number;
  total_estimated_cost: number;
  expected_inspections: number;
  expected_replacements: number;
  vehicles_affected: number;
  cost_by_component_type: Record<string, number>;
  cost_by_priority: Record<string, number>;
  top_contributors: {
    vehicle_identifier: string | null;
    component_serial_number: string | null;
    component_type: string | null;
    maintenance_priority: string;
    forecast_event: string;
    estimated_cost: number;
    reason: string;
  }[];
}

export interface CostEvent {
  vehicle_id: number;
  vehicle_identifier: string | null;
  component_id: number;
  component_serial_number: string | null;
  component_type: string | null;
  health_status: string | null;
  predicted_rul_days: number | null;
  failure_probability: number | null;
  risk_level: string | null;
  maintenance_priority: string;
  maintenance_window: string | null;
  forecast_event: string;
  estimated_cost: number;
  expected_within_days: number;
  horizons: number[];
  beyond_horizon: boolean;
  reasoning: string;
  stale_assessment: boolean;
  confidence: string | null;
  recommendation_status: string | null;
  cost_assumption_notes: string | null;
  currency: string;
}

export interface SkippedComponent {
  vehicle_id: number;
  vehicle_identifier: string;
  component_id: number;
  component_type: string;
  reason: string;
}

export interface CostForecastRun {
  forecast_id: number;
  run_id: string;
  scenario: CostScenario;
  horizons: number[];
  generated_at: string;
  currency: string;
  total_estimated_cost: number;
  base_estimated_cost: number;
  contingency_amount: number;
  budget_30_day: number;
  budget_60_day: number;
  budget_90_day: number;
  horizon_summaries: Record<string, HorizonSummary>;
  events: CostEvent[];
  skipped: SkippedComponent[];
  assumptions: string[];
  limitations: string[];
  cost_assumptions: {
    currency: string;
    contingency_percent: number;
    components: Record<string, Record<string, number | string>>;
    default_component: Record<string, number | string>;
  };
}