import { apiClient } from './client';
import type { Component } from '../types/api';

export async function fetchComponents(): Promise<Component[]> {
  const { data } = await apiClient.get<Component[]>('/components');
  return data;
}