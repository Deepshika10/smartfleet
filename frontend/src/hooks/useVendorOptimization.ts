import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { fetchLatestVendorOptimization, fetchVendorRecommendations, runVendorOptimization } from '../api/vendor';

export function useLatestVendorOptimization() {
  return useQuery({
    queryKey: ['vendorOptimization', 'latest'],
    queryFn: fetchLatestVendorOptimization,
    staleTime: 30_000,
  });
}

export function useRunVendorOptimization() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: runVendorOptimization,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['vendorOptimization'] });
    },
  });
}

export function useVendorRecommendations(vehicleId: number | null, componentId: number | null, history = false) {
  return useQuery({
    queryKey: ['vendorOptimization', 'pair', vehicleId, componentId, history],
    queryFn: () => fetchVendorRecommendations(vehicleId as number, componentId as number, history),
    enabled: vehicleId !== null && componentId !== null,
    staleTime: 30_000,
  });
}