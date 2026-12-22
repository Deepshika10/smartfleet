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

export interface DegradationInfo {
  available: boolean;
  value: number | null;
  metric: string | null;
  unit: string | null;
  basis?: string | null;
  reason?: string | null;
  details?: Record<string, unknown>;
}

export interface HealthIndicator {
  name?: string;
  value?: number | null;
  unit?: string | null;
  basis?: string | null;
  note?: string;
  [key: string]: unknown;
}

export interface AbnormalFlag {
  code: string;
  severity?: string;
  metric?: string;
  value?: number | null;
  threshold?: number | null;
  message?: string;
}

/** Serialized Digital Twin state (legacy Brake Pad flat keys + additive metadata). */
export interface DigitalTwin {
  vehicle_id: number;
  component_id: number;
  health_score: number | null;
  degradation_rate: number | null;
  temperature: number | null;
  thickness: number | null;
  braking_frequency: number | null;
  mileage: number | null;
  status: string;
  last_updated: string | null;
  id?: number;
  component_type?: string | null;
  health_status?: string | null;
  health_confidence?: string | null;
  degradation?: DegradationInfo;
  health_indicators?: HealthIndicator[];
  abnormal_flags?: AbnormalFlag[];
  data_sufficiency?: Record<string, unknown>;
  quality_flags?: string[];
  reasons?: string[];
  explanation?: Record<string, unknown>;
  assumptions?: string[];
  strategy?: Record<string, unknown>;
  telemetry?: Record<string, unknown> | null;
  data_provenance?: string | null;
}

export interface DigitalTwinError {
  error: string;
}

export type DigitalTwinResponse = DigitalTwin | DigitalTwinError;

export function isDigitalTwinError(value: unknown): value is DigitalTwinError {
  return typeof value === 'object' && value !== null && 'error' in value;
}

/** A single component entry in the vehicle-level Digital Twin overview. */
export interface DigitalTwinOverviewComponent {
  component_id: number;
  component_type: string;
  component_serial_number: string | null;
  has_state: boolean;
  error?: string;
  health_score: number | null;
  health_status: string | null;
  health_confidence: string | null;
  status: string | null;
  degradation: DegradationInfo;
  health_indicators: HealthIndicator[];
  abnormal_flags: AbnormalFlag[];
  data_sufficiency: Record<string, unknown>;
  quality_flags: string[];
  last_updated: string | null;
  digital_twin?: DigitalTwin;
}

export interface DigitalTwinOverview {
  vehicle_id: number;
  vehicle_identifier: string;
  component_count: number;
  components: DigitalTwinOverviewComponent[];
  missing_component_ids: number[];
}

export interface DigitalTwinHistory {
  vehicle_id: number;
  component_id: number;
  component_type: string;
  states: DigitalTwin[];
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