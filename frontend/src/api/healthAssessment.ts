import { apiClient } from './client';
import type {
  HealthAssessmentResult,
  PersistedHealthAssessment,
} from '../types/healthAssessment';

/** Run (and persist) a health assessment for a component. */
export async function runHealthAssessment(
  vehicleId: number,
  componentId: number,
): Promise<HealthAssessmentResult> {
  const { data } = await apiClient.post<HealthAssessmentResult>(
    `/health-assessment/${vehicleId}/${componentId}`,
    {},
  );
  return data;
}

/** Persisted health assessments, newest first. */
export async function fetchHealthAssessments(
  vehicleId: number,
  componentId: number,
  limit = 1,
): Promise<PersistedHealthAssessment[]> {
  const { data } = await apiClient.get<PersistedHealthAssessment[]>(
    `/health-assessments/${vehicleId}/${componentId}`,
    { params: { limit } },
  );
  return data;
}
