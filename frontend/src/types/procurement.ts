export interface ProcurementAuditEvent {
  id: number;
  event_type: string;
  old_status: string | null;
  new_status: string | null;
  reason: string | null;
  actor: string | null;
  created_at: string;
}

export interface ProcurementRequest {
  procurement_request_id: number;
  request_id: string;
  run_id: string;
  vehicle_id: number;
  vehicle_identifier: string;
  component_id: number;
  component_serial_number: string | null;
  component_type: string | null;
  maintenance_recommendation_id: number;
  vendor_recommendation_id: number | null;
  maintenance_priority: string;
  quantity: number;
  unit_price: number;
  total_estimated_cost: number;
  currency: string;
  estimated_delivery_days: number | null;
  selected_vendor_id: string | null;
  selected_vendor_name: string | null;
  justification: string;
  reasoning: string;
  evidence: string[];
  stale_assessment: boolean;
  stale_vendor_recommendation: boolean;
  confidence: string | null;
  status: string;
  status_updated_at: string | null;
  approval_reason: string | null;
  approved_by: string | null;
  approved_at: string | null;
  rejection_reason: string | null;
  cancelled_reason: string | null;
  created_at: string;
  audit_events: ProcurementAuditEvent[];
}

export interface ProcurementRun {
  run_id: string;
  generated_at: string;
  currency: string;
  summary: {
    components_processed: number;
    requests_created: number;
    skipped: number;
    currency: string;
  };
  requests: ProcurementRequest[];
  skipped: { vehicle_id: number; vehicle_identifier: string; component_id: number; reason: string }[];
}

export interface ProcurementListResponse {
  count: number;
  requests: ProcurementRequest[];
}