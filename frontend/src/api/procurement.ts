import { apiClient } from './client';
import type { ProcurementAuditEvent, ProcurementListResponse, ProcurementRequest, ProcurementRun } from '../types/procurement';

export async function runProcurement(): Promise<ProcurementRun> {
  const { data } = await apiClient.post<ProcurementRun>('/procurement-requests/run', {});
  return data;
}

export async function fetchLatestProcurement(): Promise<ProcurementRun> {
  const { data } = await apiClient.get<ProcurementRun>('/procurement-requests/latest');
  return data;
}

export async function fetchProcurementRequest(requestId: string): Promise<ProcurementRequest> {
  const { data } = await apiClient.get<ProcurementRequest>(`/procurement-requests/${requestId}`);
  return data;
}

export async function listProcurementRequests(params: {
  vehicleId?: number | null;
  componentId?: number | null;
  status?: string;
  limit?: number;
}): Promise<ProcurementListResponse> {
  const { data } = await apiClient.get<ProcurementListResponse>('/procurement-requests', {
    params: {
      vehicle_id: params.vehicleId ?? undefined,
      component_id: params.componentId ?? undefined,
      status: params.status && params.status !== 'ALL' ? params.status : undefined,
      limit: params.limit ?? 50,
    },
  });
  return data;
}

export async function fetchProcurementHistory(requestId: string) {
  const { data } = await apiClient.get<{ request_id: string; events: ProcurementAuditEvent[] }>(
    `/procurement-requests/${requestId}/history`
  );
  return data;
}

export async function approveProcurement(requestId: string, reason: string, approvedBy?: string) {
  const { data } = await apiClient.patch<ProcurementRequest>(`/procurement-requests/${requestId}/approve`, {
    reason: reason.trim(),
    approved_by: approvedBy?.trim() || undefined,
  });
  return data;
}

export async function rejectProcurement(requestId: string, reason: string) {
  const { data } = await apiClient.patch<ProcurementRequest>(`/procurement-requests/${requestId}/reject`, {
    reason: reason.trim(),
  });
  return data;
}

export async function cancelProcurement(requestId: string, reason: string) {
  const { data } = await apiClient.patch<ProcurementRequest>(`/procurement-requests/${requestId}/cancel`, {
    reason: reason.trim(),
  });
  return data;
}