import { useQuery } from '@tanstack/react-query';

import { fetchSensorReadings } from '../api/sensorReadings';

export function useSensorReadings(vehicleId: number | null, componentId: number | null, limit = 50) {
  return useQuery({
    queryKey: ['sensorReadings', vehicleId, componentId, limit],
    queryFn: () => fetchSensorReadings({ vehicleId: vehicleId ?? undefined, componentId: componentId ?? undefined, limit }),
    enabled: vehicleId !== null || componentId !== null,
    staleTime: 15_000,
  });
}