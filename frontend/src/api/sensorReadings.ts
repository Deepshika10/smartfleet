import { apiClient } from './client';

export interface SensorReading {
  id: number;
  vehicle_id: number;
  component_id: number;
  timestamp: string;
  temperature: number | null;
  thickness: number | null;
  braking_frequency: number | null;
  mileage: number;
  tread_depth_mm?: number | null;
  tire_pressure_psi?: number | null;
  tire_temperature_c?: number | null;
  alignment_status?: string | null;
  oil_temperature_c?: number | null;
  oil_viscosity_cst?: number | null;
  oil_pressure_bar?: number | null;
  oil_contamination_pct?: number | null;
  engine_hours?: number | null;
  state_of_charge_pct?: number | null;
  battery_temperature_c?: number | null;
  charge_cycles?: number | null;
  internal_resistance_mohm?: number | null;
  voltage_v?: number | null;
}

export async function fetchSensorReadings(params: {
  vehicleId?: number;
  componentId?: number;
  limit?: number;
}): Promise<SensorReading[]> {
  const { data } = await apiClient.get<SensorReading[]>('/sensor-readings', {
    params: {
      vehicle_id: params.vehicleId,
      component_id: params.componentId,
      limit: params.limit ?? 100,
    },
  });
  return data;
}