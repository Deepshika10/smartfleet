import { apiClient } from './client';
import type { MaintenanceRecommendation, MaintenanceRun, MaintenanceStatus } from '../types/maintenance';

export async function fetchLatestMaintenance(): Promise<MaintenanceRun> {
  const { data } = await apiClient.get<MaintenanceRun>('/maintenance-schedule/latest');
  return data;
}

export async function fetchMaintenanceForPair(
  vehicleId: number,
  componentId: number,
  history = false
): Promise<{ recommendations: MaintenanceRecommendation[] }> {
  const { data } = await apiClient.get<{ recommendations: MaintenanceRecommendation[] }>(
    `/maintenance-schedule/${vehicleId}/${componentId}`,
    { params: { history } }
  );
  return data;
}

export async function runMaintenanceSchedule(
  staleSeconds = 600,
  graceSeconds = 120
): Promise<MaintenanceRun> {
  const { data } = await apiClient.post<MaintenanceRun>('/maintenance-schedule/run', null, {
    params: { stale_seconds: staleSeconds, grace_seconds: graceSeconds },
  });
  return data;
}

export async function updateMaintenanceStatus(
  recommendationId: number,
  status: MaintenanceStatus
): Promise<MaintenanceRecommendation> {
  const { data } = await apiClient.patch<MaintenanceRecommendation>(
    `/maintenance-schedule/${recommendationId}/status`,
    { status }
  );
  return data;
}