import { apiClient } from './client';
import type { Vehicle } from '../types/api';

export async function fetchVehicles(): Promise<Vehicle[]> {
  const { data } = await apiClient.get<Vehicle[]>('/vehicles');
  return data;
}