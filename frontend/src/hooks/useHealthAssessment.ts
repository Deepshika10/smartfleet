import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  fetchHealthAssessments,
  runHealthAssessment,
} from '../api/healthAssessment';

/** Latest persisted assessment (used to show historical context). */
export function useLatestHealthAssessment(
  vehicleId: number | null,
  componentId: number | null,
) {
  return useQuery({
    queryKey: ['healthAssessmentLatest', vehicleId, componentId],
    queryFn: () => fetchHealthAssessments(vehicleId as number, componentId as number, 1),
    enabled: vehicleId !== null && componentId !== null,
    staleTime: 30_000,
    retry: false,
  });
}

export function useRunHealthAssessment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ vehicleId, componentId }: { vehicleId: number; componentId: number }) =>
      runHealthAssessment(vehicleId, componentId),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({
        queryKey: ['healthAssessmentLatest', vars.vehicleId, vars.componentId],
      });
    },
  });
}
