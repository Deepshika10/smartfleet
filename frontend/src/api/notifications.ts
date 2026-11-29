import { apiClient } from './client';
import type {
  Notification,
  NotificationListResponse,
  NotificationRunResult,
  NotificationSummary,
} from '../types/notification';

export async function processNotifications(vehicleId?: number | null, componentId?: number | null) {
  const { data } = await apiClient.post<NotificationRunResult>('/notifications/process', null, {
    params: { vehicle_id: vehicleId ?? undefined, component_id: componentId ?? undefined },
  });
  return data;
}

export async function fetchNotifications(params: {
  limit?: number;
  offset?: number;
  unreadOnly?: boolean;
  category?: string | null;
  severity?: string | null;
  vehicleId?: number | null;
  componentId?: number | null;
}) {
  const { data } = await apiClient.get<NotificationListResponse>('/notifications/latest', {
    params: {
      limit: params.limit ?? 50,
      offset: params.offset ?? 0,
      unread_only: params.unreadOnly ?? false,
      category: params.category && params.category !== 'ALL' ? params.category : undefined,
      severity: params.severity && params.severity !== 'ALL' ? params.severity : undefined,
      vehicle_id: params.vehicleId ?? undefined,
      component_id: params.componentId ?? undefined,
    },
  });
  return data;
}

export async function fetchNotification(id: string) {
  const { data } = await apiClient.get<Notification>(`/notifications/${id}`);
  return data;
}

export async function fetchNotificationSummary() {
  const { data } = await apiClient.get<NotificationSummary>('/notifications/summary');
  return data;
}

export async function fetchNotificationHistory(limit = 50) {
  const { data } = await apiClient.get<{ count: number; notifications: Notification[] }>('/notifications/history', {
    params: { limit },
  });
  return data;
}

export async function markNotificationRead(id: string) {
  const { data } = await apiClient.patch<Notification>(`/notifications/${id}/read`, {});
  return data;
}

export async function markNotificationAcknowledged(id: string) {
  const { data } = await apiClient.patch<Notification>(`/notifications/${id}/acknowledge`, {});
  return data;
}

export async function resolveNotification(id: string, reason: string) {
  const { data } = await apiClient.patch<Notification>(`/notifications/${id}/resolve`, { reason: reason.trim() });
  return data;
}

export async function dismissNotification(id: string, reason?: string) {
  const { data } = await apiClient.patch<Notification>(`/notifications/${id}/dismiss`, reason ? { reason: reason.trim() } : {});
  return data;
}