import { useMutation } from '@tanstack/react-query';

import { predictComponent } from '../api/componentPredictions';

export function useComponentPrediction() {
  return useMutation({
    mutationFn: ({ vehicleId, componentId }: { vehicleId: number; componentId: number }) =>
      predictComponent(vehicleId, componentId),
  });
}
