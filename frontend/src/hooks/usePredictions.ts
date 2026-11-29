import { useMutation } from '@tanstack/react-query';

import {
  calculateFailureProbability,
  explainLstm,
  predictLstm,
} from '../api/predictions';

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