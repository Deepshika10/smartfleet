import { apiClient } from './client';
import type {
  DigitalTwinHistory,
  DigitalTwinOverview,
  DigitalTwinResponse,
} from '../types/api';

export async function fetchDigitalTwin(
  vehicleId: number,
  componentId: number,
): Promise<DigitalTwinResponse> {
  const { data } = await apiClient.get<DigitalTwinResponse>(
    `/digital-twin/${vehicleId}/${componentId}`,
  );
  return data;
}

export async function refreshDigitalTwin(
  vehicleId: number,
  componentId: number,
): Promise<DigitalTwinResponse> {
  const { data } = await apiClient.post<DigitalTwinResponse>(
    `/digital-twin/update/${vehicleId}/${componentId}`,
    {},
  );
  return data;
}

/** Latest Digital Twin state for every component owned by a vehicle. */
export async function fetchDigitalTwinOverview(
  vehicleId: number,
): Promise<DigitalTwinOverview> {
  const { data } = await apiClient.get<DigitalTwinOverview>(
    `/digital-twin/overview/${vehicleId}`,
  );
  return data;
}

/** Append-only Digital Twin history, newest first. */
export async function fetchDigitalTwinHistory(
  vehicleId: number,
  componentId: number,
  limit = 50,
): Promise<DigitalTwinHistory> {
  const { data } = await apiClient.get<DigitalTwinHistory>(
    `/digital-twin/${vehicleId}/${componentId}/history`,
    { params: { limit } },
  );
  return data;
}
