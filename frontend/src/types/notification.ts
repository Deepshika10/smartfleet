export type NotificationStatus = 'UNREAD' | 'READ' | 'ACKNOWLEDGED' | 'RESOLVED';

export interface Notification {
  notification_id: string;
  run_id: string | null;
  vehicle_id: number | null;
  component_id: number | null;
  related_entity_type: string | null;
  related_entity_id: string | null;
  category: string;
  severity: string;
  title: string;
  message: string;
  details: unknown[];
  source_module: string | null;
  dedup_key: string;
  status: NotificationStatus;
  read_at: string | null;
  acknowledged_at: string | null;
  resolved_at: string | null;
  resolution_reason: string | null;
  occurrence_count: number;
  last_seen: string | null;
  expires_at: string | null;
  metadata: unknown[];
  created_at: string;
}

export interface NotificationRunResult {
  run_id: string;
  started_at: string;
  completed_at: string;
  filters: { vehicle_id: number | null; component_id: number | null };
  sources_evaluated: string[];
  notifications_created: number;
  duplicates_skipped: number;
  notifications_resolved: number;
  errors: string[];
  status: 'COMPLETED' | 'PARTIAL';
}

export interface NotificationSummary {
  total: number;
  unread: number;
  by_severity: Record<string, number>;
  by_category: Record<string, number>;
  by_status: Record<string, number>;
}

export interface NotificationListResponse {
  total: number;
  limit: number;
  offset: number;
  notifications: Notification[];
}