import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { fetchDigitalTwin, refreshDigitalTwin } from '../api/digitalTwin';
export function useDigitalTwin(vehicleId: number | null, componentId: number | null) {
  return useQuery({
    queryKey: ['digitalTwin', vehicleId, componentId],
    queryFn: () => fetchDigitalTwin(vehicleId as number, componentId as number),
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
    },
  });
}
