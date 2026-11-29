import { apiClient } from './client';
import type { VendorOptimizationRun, VendorRecommendation } from '../types/vendor';

export async function runVendorOptimization(): Promise<VendorOptimizationRun> {
  const { data } = await apiClient.post<VendorOptimizationRun>('/vendor-optimization/run', {});
  return data;
}

export async function fetchLatestVendorOptimization(): Promise<VendorOptimizationRun> {
  const { data } = await apiClient.get<VendorOptimizationRun>('/vendor-optimization/latest');
  return data;
}

export async function fetchVendorRecommendations(
  vehicleId: number,
  componentId: number,
  history = false
): Promise<{ recommendations: VendorRecommendation[] }> {
  const { data } = await apiClient.get<{ recommendations: VendorRecommendation[] }>(
    `/vendor-optimization/${vehicleId}/${componentId}`,
    { params: { history } }
  );
  return data;
}

export async function fetchVendorHistory(limit = 20) {
  const { data } = await apiClient.get<{ count: number; runs: Array<Record<string, unknown>> }>('/vendor-optimization/history', {
    params: { limit },
  });
  return data;
}