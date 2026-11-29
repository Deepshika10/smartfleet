export interface Vehicle {
  id: number;
  vehicle_id: string;
  vehicle_model: string;
  manufacture_year: number | null;
  mileage: number;
  created_at: string;
  updated_at: string;
}

export interface Component {
  id: number;
  vehicle_id: number;
  component_type: string;
  component_serial_number: string | null;
  current_status: string;
  installation_date: string;
  created_at: string;
}

export interface DigitalTwin {
  vehicle_id: number;
  component_id: number;
  health_score: number;
  degradation_rate: number;
  temperature: number;
  thickness: number;
  braking_frequency: number;
  mileage: number;
  status: string;
  last_updated: string;
}

export interface DigitalTwinError {
  error: string;
}

export type DigitalTwinResponse = DigitalTwin | DigitalTwinError;

export function isDigitalTwinError(value: unknown): value is DigitalTwinError {
  return typeof value === 'object' && value !== null && 'error' in value;
}

export interface MaintenanceRecommendation {
  vehicle_id: number;
  vehicle_identifier: string;
  component_id: number;
  component_type?: string;
  component_serial_number?: string | null;
  health_status: string | null;
  predicted_rul_days?: number | null;
  failure_probability?: number | null;
  risk_level?: string | null;
  uncertainty_days?: number | null;
  confidence?: string | null;
  maintenance_priority: string;
  recommended_action?: string;
  maintenance_window?: string;
  stale_assessment?: boolean;
  stale_reason?: string | null;
  freshness_seconds?: number | null;
  created_at: string;
}

export interface MaintenanceRun {
  run_id: string;
  generated_at: string;
  summary: Record<string, number>;
  recommendations: MaintenanceRecommendation[];
  skipped: unknown[];
}