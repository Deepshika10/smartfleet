import axios from 'axios';

import { API_BASE_URL, API_TIMEOUT_MS } from './config';

export function normalizeApiError(error: unknown): Error {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status;
    const data = error.response?.data;
    let message = '';

    if (data && typeof data === 'object') {
      const detail = (data as { detail?: unknown }).detail;
      if (Array.isArray(detail)) {
        message = detail
          .map((item) => {
            if (typeof item === 'string') return item;
            if (item && typeof item === 'object') {
              const msg = (item as { msg?: unknown }).msg;
              const loc = (item as { loc?: unknown }).loc;
              const locText = Array.isArray(loc) ? loc.join('.') : '';
              if (typeof msg === 'string') return locText ? `${locText}: ${msg}` : msg;
            }
            return String(item);
          })
          .join('; ');
      } else if (typeof detail === 'string') {
        message = detail;
      } else if (detail !== undefined && detail !== null) {
        message = String(detail);
      } else if (typeof (data as { message?: unknown }).message === 'string') {
        message = (data as { message: string }).message;
      }
    }

    if (!message) {
      if (error.code === 'ECONNABORTED') message = 'Request timed out. Please try again.';
      else if (!error.response) message = 'Unable to reach the SmartFleet backend. Check that it is running.';
      else message = `Request failed with status ${status ?? 'unknown'}.`;
    }

    return new Error(message);
  }

  if (error instanceof Error) return error;
  return new Error('Unexpected error');
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: API_TIMEOUT_MS,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(normalizeApiError(error))
);