import { http, HttpResponse } from 'msw';

export const handlers = [
  http.get('/api/notifications/summary', () => HttpResponse.json({ total: 0, unread: 0, by_severity: {}, by_category: {}, by_status: {} })),
  http.get('/api/vehicles', () => HttpResponse.json([])),
  http.get('/api/components', () => HttpResponse.json([])),
  http.get('/api/maintenance-schedule/latest', () => HttpResponse.json({ run_id: null, generated_at: null, summary: {}, recommendations: [], skipped: [] })),
];