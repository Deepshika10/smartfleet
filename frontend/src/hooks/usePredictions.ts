import { useMutation, useQuery } from '@tanstack/react-query';

import {
  calculateFailureProbability,
  explainLstm,
  fetchLatestFailureProbability,
  fetchLatestRulUncertainty,
  predictLstm,
} from '../api/predictions';

export function usePersistedRulUncertainty(
  vehicleId: number | null,
  componentId: number | null,
  enabled = true
) {
  return useQuery({
    queryKey: ['rulUncertainty', 'latest', vehicleId, componentId],
    queryFn: () => fetchLatestRulUncertainty(vehicleId as number, componentId as number, 1),
    enabled: enabled && vehicleId !== null && componentId !== null,
    staleTime: 30_000,
  });
}

export function usePersistedFailureProbability(
  vehicleId: number | null,
  componentId: number | null,
  enabled = true
) {
  return useQuery({
    queryKey: ['failureProbability', 'latest', vehicleId, componentId],
    queryFn: () => fetchLatestFailureProbability(vehicleId as number, componentId as number, 1),
    enabled: enabled && vehicleId !== null && componentId !== null,
    staleTime: 30_000,
  });
}

export function usePredictLstm() {
  return useMutation({
    mutationFn: ({ vehicleId, componentId }: { vehicleId: number; componentId: number }) =>
      predictLstm(vehicleId, componentId),
  });
}

export function useFailureProbability() {
  return useMutation({
    mutationFn: ({ vehicleId, componentId }: { vehicleId: number; componentId: number }) =>
      calculateFailureProbability(vehicleId, componentId),
  });
}

export function useExplainLstm() {
  return useMutation({
    mutationFn: ({ vehicleId, componentId }: { vehicleId: number; componentId: number }) =>
      explainLstm(vehicleId, componentId),
  });
}