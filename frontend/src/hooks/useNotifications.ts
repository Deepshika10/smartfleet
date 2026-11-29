import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  dismissNotification,
  fetchNotification,
  fetchNotificationHistory,
  fetchNotifications,
  fetchNotificationSummary,
  markNotificationAcknowledged,
  markNotificationRead,
  processNotifications,
  resolveNotification,
} from '../api/notifications';

export function useNotifications(params: {
  limit?: number;
  offset?: number;
  unreadOnly?: boolean;
  category?: string | null;
  severity?: string | null;
  vehicleId?: number | null;
  componentId?: number | null;
}) {
  return useQuery({
    queryKey: ['notifications', 'latest', params],
    queryFn: () => fetchNotifications(params),
    staleTime: 30_000,
  });
}

export function useNotificationSummary() {
  return useQuery({
    queryKey: ['notifications', 'summary'],
    queryFn: fetchNotificationSummary,
    staleTime: 30_000,
  });
}

export function useNotificationHistory(limit = 50) {
  return useQuery({
    queryKey: ['notifications', 'history', limit],
    queryFn: () => fetchNotificationHistory(limit),
    staleTime: 30_000,
  });
}

export function useNotification(id: string | null) {
  return useQuery({
    queryKey: ['notifications', 'item', id],
    queryFn: () => fetchNotification(id as string),
    enabled: !!id,
    staleTime: 30_000,
  });
}

export function useProcessNotifications() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ vehicleId, componentId }: { vehicleId?: number | null; componentId?: number | null }) =>
      processNotifications(vehicleId, componentId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['notifications'] });
    },
  });
}

export function useMarkRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => markNotificationRead(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  });
}

export function useMarkAcknowledged() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => markNotificationAcknowledged(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  });
}

export function useResolveNotification() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => resolveNotification(id, reason),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  });
}

export function useDismissNotification() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason?: string }) => dismissNotification(id, reason),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  });
}