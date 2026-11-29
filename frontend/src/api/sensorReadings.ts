import { apiClient } from './client';

export interface SensorReading {
  id: number;
  vehicle_id: number;
  component_id: number;
  timestamp: string;
  temperature: number;
  thickness: number;
  braking_frequency: number;
  mileage: number;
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