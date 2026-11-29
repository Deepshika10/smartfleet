import { apiClient } from './client';
import type {
  FailureProbabilityResult,
  LstmPredictionResult,
  PersistedFailureProbability,
  PersistedRulUncertainty,
  RulUncertaintyResult,
  SemanticError,
  ShapExplanationResult,
} from '../types/predictions';

function isSemanticError(value: unknown): value is SemanticError {
  return typeof value === 'object' && value !== null && 'error' in value && typeof (value as { error: unknown }).error === 'string';
}

export async function predictLstm(vehicleId: number, componentId: number): Promise<LstmPredictionResult> {
  const { data } = await apiClient.post<LstmPredictionResult | SemanticError>(
    `/predict-lstm/${vehicleId}/${componentId}`,
    {}
  );
  if (isSemanticError(data)) throw new Error(data.error);
  return data;
}

export async function calculateFailureProbability(
  vehicleId: number,
  componentId: number
): Promise<FailureProbabilityResult> {
  const { data } = await apiClient.post<FailureProbabilityResult | SemanticError>(
    `/failure-probability/${vehicleId}/${componentId}`,
    {}
  );
  if (isSemanticError(data)) throw new Error(data.error);
  return data;
}

export async function explainLstm(vehicleId: number, componentId: number): Promise<ShapExplanationResult> {
  const { data } = await apiClient.post<ShapExplanationResult | SemanticError>(
    `/explain-lstm/${vehicleId}/${componentId}`,
    {}
  );
  if (isSemanticError(data)) throw new Error(data.error);
  return data;
}

export async function predictRulUncertainty(vehicleId: number, componentId: number): Promise<RulUncertaintyResult> {
  const { data } = await apiClient.post<RulUncertaintyResult | SemanticError>(
    `/predict-rul-uncertainty/${vehicleId}/${componentId}`,
    {}
  );
  if (isSemanticError(data)) throw new Error(data.error);
  return data;
}

export async function fetchLatestRulUncertainty(vehicleId: number, componentId: number, limit = 1): Promise<PersistedRulUncertainty[]> {
  const { data } = await apiClient.get<PersistedRulUncertainty[]>(`/rul-uncertainty/${vehicleId}/${componentId}`, {
    params: { limit },
  });
  return data;
}

export async function fetchLatestFailureProbability(vehicleId: number, componentId: number, limit = 1): Promise<PersistedFailureProbability[]> {
  const { data } = await apiClient.get<PersistedFailureProbability[]>(`/failure-probability/${vehicleId}/${componentId}`, {
    params: { limit },
  });
  return data;
}