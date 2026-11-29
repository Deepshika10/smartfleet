import { apiClient } from './client';
import type { DigitalTwinResponse } from '../types/api';

export async function fetchDigitalTwin(vehicleId: number, componentId: number): Promise<DigitalTwinResponse> {
  const { data } = await apiClient.get<DigitalTwinResponse>(`/digital-twin/${vehicleId}/${componentId}`);
  return data;
}

export async function refreshDigitalTwin(vehicleId: number, componentId: number): Promise<DigitalTwinResponse> {
  const { data } = await apiClient.post<DigitalTwinResponse>(`/digital-twin/update/${vehicleId}/${componentId}`, {});
  return data;
}