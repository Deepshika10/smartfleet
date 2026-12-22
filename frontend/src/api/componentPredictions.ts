import { apiClient } from './client';
import type { ComponentPredictionResult } from '../types/componentPredictions';

export async function predictComponent(
  vehicleId: number,
  componentId: number,
): Promise<ComponentPredictionResult> {
  const { data } = await apiClient.post<ComponentPredictionResult>(
    `/component-predictions/${vehicleId}/${componentId}`,
    {},
  );
  return data;
}
