import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  approveProcurement,
  cancelProcurement,
  fetchLatestProcurement,
  fetchProcurementHistory,
  fetchProcurementRequest,
  listProcurementRequests,
  rejectProcurement,
  runProcurement,
} from '../api/procurement';

export function useLatestProcurement() {
  return useQuery({
    queryKey: ['procurement', 'latest'],
    queryFn: fetchLatestProcurement,
    staleTime: 30_000,
  });
}

export function useProcurementList(params: { vehicleId?: number | null; componentId?: number | null; status?: string; limit?: number }) {
  return useQuery({
    queryKey: ['procurement', 'list', params],
    queryFn: () => listProcurementRequests(params),
    staleTime: 30_000,
  });
}

export function useProcurementRequest(requestId: string | null) {
  return useQuery({
    queryKey: ['procurement', 'request', requestId],
    queryFn: () => fetchProcurementRequest(requestId as string),
    enabled: !!requestId,
    staleTime: 30_000,
  });
}

export function useProcurementHistory(requestId: string | null) {
  return useQuery({
    queryKey: ['procurement', 'history', requestId],
    queryFn: () => fetchProcurementHistory(requestId as string),
    enabled: !!requestId,
    staleTime: 30_000,
  });
}

export function useRunProcurement() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: runProcurement,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['procurement'] });
    },
  });
}

export function useApproveProcurement() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ requestId, reason, approvedBy }: { requestId: string; reason: string; approvedBy?: string }) =>
      approveProcurement(requestId, reason, approvedBy),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['procurement'] });
    },
  });
}

export function useRejectProcurement() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ requestId, reason }: { requestId: string; reason: string }) => rejectProcurement(requestId, reason),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['procurement'] });
    },
  });
}

export function useCancelProcurement() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ requestId, reason }: { requestId: string; reason: string }) => cancelProcurement(requestId, reason),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['procurement'] });
    },
  });
}