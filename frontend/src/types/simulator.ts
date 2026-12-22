export interface SimulatorConfigVehicle {
  vehicle_id: string;
  profile: string;
  start_thickness_mm: number;
  start_mileage_km: number;
  component_type: string;
  component_id: number | null;
}

export interface SimulatorConfigComponent {
  vehicle_id: string;
  component_id: number;
  component_type: string;
  profile: string;
  start_thickness_mm: number;
  start_mileage_km: number;
}

export interface SimulatorConfig {
  vehicles: SimulatorConfigVehicle[];
  components: SimulatorConfigComponent[];
  profiles: string[];
  scenarios: string[];
}

export interface SimulatorTickResult {
  reading_id: number;
  vehicle_id: number;
  component_id: number;
  temperature?: number;
  thickness?: number;
  braking_frequency?: number;
  mileage: number;
  timestamp: string;
  reading_count: number;
  has_enough_for_lstm: boolean;
  meets_minimum_readings?: boolean;
  min_readings_required?: number;
  tread_depth_mm?: number;
  tire_pressure_psi?: number;
  tire_temperature_c?: number;
  alignment_status?: string;
  oil_temperature_c?: number;
  oil_viscosity_cst?: number;
  oil_pressure_bar?: number;
  oil_contamination_pct?: number;
  engine_hours?: number;
  state_of_charge_pct?: number;
  battery_temperature_c?: number;
  charge_cycles?: number;
  internal_resistance_mohm?: number;
  voltage_v?: number;
  profile: string;
  scenario: string;
}

export type SimulatorState = 'IDLE' | 'RUNNING' | 'PAUSED' | 'STOPPED' | 'ERROR';

export interface SimulatorEvent {
  id: string;
  timestamp: string;
  type: 'started' | 'paused' | 'resumed' | 'stopped' | 'reset' | 'tick_success' | 'tick_error';
  message: string;
}
