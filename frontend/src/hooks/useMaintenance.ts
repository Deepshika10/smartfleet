import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { fetchLatestMaintenance, runMaintenanceSchedule, updateMaintenanceStatus } from '../api/maintenance';

export function useMaintenanceLatest() {
  return useQuery({
    queryKey: ['maintenance', 'latest'],
    queryFn: fetchLatestMaintenance,
    staleTime: 30_000,
  });
}

export function useRunMaintenance() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ staleSeconds, graceSeconds }: { staleSeconds?: number; graceSeconds?: number } = {}) =>
      runMaintenanceSchedule(staleSeconds, graceSeconds),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['maintenance', 'latest'] });
    },
  });
}

export function useUpdateMaintenanceStatus() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ recommendationId, status }: { recommendationId: number; status: 'APPROVED' | 'COMPLETED' | 'CANCELLED' }) =>
      updateMaintenanceStatus(recommendationId, status),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['maintenance', 'latest'] });
    },
  });
}