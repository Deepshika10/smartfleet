import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  fetchDigitalTwin,
  fetchDigitalTwinHistory,
  fetchDigitalTwinOverview,
  refreshDigitalTwin,
} from '../api/digitalTwin';

export function useDigitalTwin(vehicleId: number | null, componentId: number | null) {
  return useQuery({
    queryKey: ['digitalTwin', vehicleId, componentId],
    queryFn: () => fetchDigitalTwin(vehicleId as number, componentId as number),
    enabled: vehicleId !== null && componentId !== null,
    staleTime: 15_000,
    retry: false,
  });
}

/** Vehicle-level overview: latest state for every component. */
export function useDigitalTwinOverview(vehicleId: number | null) {
  return useQuery({
    queryKey: ['digitalTwinOverview', vehicleId],
    queryFn: () => fetchDigitalTwinOverview(vehicleId as number),
    enabled: vehicleId !== null,
    staleTime: 15_000,
    retry: false,
  });
}

/** Component Digital Twin history (newest first). */
export function useDigitalTwinHistory(vehicleId: number | null, componentId: number | null) {
  return useQuery({
    queryKey: ['digitalTwinHistory', vehicleId, componentId],
    queryFn: () => fetchDigitalTwinHistory(vehicleId as number, componentId as number),
    enabled: vehicleId !== null && componentId !== null,
    staleTime: 15_000,
    retry: false,
  });
}

export function useRefreshDigitalTwin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ vehicleId, componentId }: { vehicleId: number; componentId: number }) =>
      refreshDigitalTwin(vehicleId, componentId),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ['digitalTwin', vars.vehicleId, vars.componentId] });
      qc.invalidateQueries({ queryKey: ['digitalTwinHistory', vars.vehicleId, vars.componentId] });
      qc.invalidateQueries({ queryKey: ['digitalTwinOverview', vars.vehicleId] });
    },
  });
}
