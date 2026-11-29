import { apiClient } from './client';
import type { CostEvent, CostForecastRun } from '../types/costForecast';

export async function runCostForecast(
  scenario: string,
  horizons: number[],
  staleSeconds = 600,
  graceSeconds = 120
): Promise<CostForecastRun> {
  const { data } = await apiClient.post<CostForecastRun>('/cost-forecast/run', null, {
    params: {
      scenario,
      horizons: horizons.join(','),
      stale_seconds: staleSeconds,
      grace_seconds: graceSeconds,
    },
  });
  return data;
}

export async function fetchLatestCostForecast(scenario?: string, horizon?: number): Promise<CostForecastRun> {
  const { data } = await apiClient.get<CostForecastRun>('/cost-forecast/latest', {
    params: { scenario, horizon },
  });
  return data;
}

export async function fetchCostForecastHistory(limit = 20) {
  const { data } = await apiClient.get<{ count: number; runs: Array<Record<string, unknown>> }>('/cost-forecast/history', {
    params: { limit },
  });
  return data;
}

export async function fetchVehicleCostForecast(vehicleId: number, scenario?: string, horizon = 90) {
  const { data } = await apiClient.get<{ vehicle_id: number; vehicle_identifier: string; scenario: string; horizon: number; events: CostEvent[]; generated_at: string }>(
    `/cost-forecast/${vehicleId}`,
    { params: { scenario, horizon } }
  );
  return data;
}