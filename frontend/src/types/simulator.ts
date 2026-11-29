export interface SimulatorConfigVehicle {
  vehicle_id: string;
  profile: string;
  start_thickness_mm: number;
  start_mileage_km: number;
  component_type: string;
}

export interface SimulatorConfig {
  vehicles: SimulatorConfigVehicle[];
  profiles: string[];
  scenarios: string[];
}

export interface SimulatorTickResult {
  reading_id: number;
  vehicle_id: number;
  component_id: number;
  temperature: number;
  thickness: number;
  braking_frequency: number;
  mileage: number;
  timestamp: string;
  reading_count: number;
  has_enough_for_lstm: boolean;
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
