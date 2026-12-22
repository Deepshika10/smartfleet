import { http, HttpResponse } from 'msw';

export const handlers = [
  http.get('/api/notifications/summary', () => HttpResponse.json({ total: 0, unread: 0, by_severity: {}, by_category: {}, by_status: {} })),
  http.get('/api/vehicles', () => HttpResponse.json([])),
  http.get('/api/components', () => HttpResponse.json([])),
  http.get('/api/maintenance-schedule/latest', () => HttpResponse.json({ run_id: null, generated_at: null, summary: {}, recommendations: [], skipped: [] })),
  http.get('/api/digital-twin/overview/:vehicleId', () =>
    HttpResponse.json({ vehicle_id: 0, vehicle_identifier: '', component_count: 0, components: [], missing_component_ids: [] }),
  ),
  http.get('/api/digital-twin/:vehicleId/:componentId/history', () =>
    HttpResponse.json({ vehicle_id: 0, component_id: 0, component_type: 'Brake Pad', states: [] }),
  ),
  http.get('/api/digital-twin/:vehicleId/:componentId', () => HttpResponse.json({ error: 'Digital Twin state not found' })),
  http.post('/api/digital-twin/update/:vehicleId/:componentId', () => HttpResponse.json({ message: 'Digital Twin updated successfully' })),
  http.get('/api/health-assessments/:vehicleId/:componentId', () => HttpResponse.json([])),
  http.post('/api/health-assessment/:vehicleId/:componentId', () =>
    HttpResponse.json({ vehicle_id: 0, component_id: 0, health_status: 'INSUFFICIENT_DATA', health: { health_score: null } }),
  ),
];
