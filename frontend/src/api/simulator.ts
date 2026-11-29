import { apiClient } from './client';
import type { SimulatorConfig, SimulatorTickResult } from '../types/simulator';

export async function fetchSimulatorConfig(): Promise<SimulatorConfig> {
  const { data } = await apiClient.get<SimulatorConfig>('/simulator/config');
  return data;
}

export async function runSimulatorTick(payload: {
  vehicleId: number;
  componentId: number;
  profile: string;
  scenario: string;
  seed?: number;
}): Promise<SimulatorTickResult> {
  const { data } = await apiClient.post<SimulatorTickResult>('/simulator/tick', {
    vehicle_id: payload.vehicleId,
    component_id: payload.componentId,
    profile: payload.profile,
    scenario: payload.scenario,
    seed: payload.seed,
  });
  return data;
}