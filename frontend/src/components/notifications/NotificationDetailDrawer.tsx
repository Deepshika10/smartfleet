import { X } from 'lucide-react';

import type { Notification } from '../../types/notification';
import { formatDate } from '../../utils/formatters';

interface Props {
  notification: Notification | null;
  onClose: () => void;
}

export function NotificationDetailDrawer({ notification, onClose }: Props) {
  if (!notification) return null;
  const n = notification;
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-slate-900/50" onClick={onClose} aria-hidden="true" />
      <div className="relative h-full w-full max-w-2xl overflow-y-auto bg-white p-6 shadow-xl dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Notification details</h2>
          <button type="button" onClick={onClose} className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800">
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="mt-4 space-y-1 text-sm">
          <p><span className="font-medium">ID:</span> {n.notification_id}</p>
          <p><span className="font-medium">Category:</span> {n.category}</p>
          <p><span className="font-medium">Severity:</span> {n.severity}</p>
          <p><span className="font-medium">Status:</span> {n.status}</p>
          <p><span className="font-medium">Vehicle:</span> {n.vehicle_id ?? '—'}</p>
          <p><span className="font-medium">Component:</span> {n.component_id ?? '—'}</p>
          <p><span className="font-medium">Source module:</span> {n.source_module ?? '—'}</p>
          <p><span className="font-medium">Related entity:</span> {n.related_entity_type ?? '—'} {n.related_entity_id ? `#${n.related_entity_id}` : ''}</p>
          <p><span className="font-medium">Created:</span> {formatDate(n.created_at)}</p>
          <p><span className="font-medium">Last seen:</span> {formatDate(n.last_seen)}</p>
          <p><span className="font-medium">Occurrence count:</span> {n.occurrence_count}</p>
          <p><span className="font-medium">Read at:</span> {formatDate(n.read_at)}</p>
          <p><span className="font-medium">Acknowledged at:</span> {formatDate(n.acknowledged_at)}</p>
          <p><span className="font-medium">Resolved at:</span> {formatDate(n.resolved_at)}</p>
          <p><span className="font-medium">Resolution reason:</span> {n.resolution_reason ?? '—'}</p>
          <p><span className="font-medium">Dedup key:</span> {n.dedup_key}</p>
          <p><span className="font-medium">Expires at:</span> {formatDate(n.expires_at)}</p>
        </div>
        <div className="mt-4">
          <h3 className="mb-1 text-sm font-semibold text-slate-900 dark:text-white">Title</h3>
          <p className="text-sm">{n.title}</p>
        </div>
        <div className="mt-3">
          <h3 className="mb-1 text-sm font-semibold text-slate-900 dark:text-white">Message</h3>
          <p className="text-sm text-slate-600 dark:text-slate-300">{n.message}</p>
        </div>
        {Array.isArray(n.details) && n.details.length > 0 && (
          <div className="mt-3">
            <h3 className="mb-1 text-sm font-semibold text-slate-900 dark:text-white">Details</h3>
            <pre className="overflow-x-auto rounded-lg bg-slate-100 p-3 text-xs dark:bg-slate-800">{JSON.stringify(n.details, null, 2)}</pre>
          </div>
        )}
        {Array.isArray(n.metadata) && n.metadata.length > 0 && (
          <div className="mt-3">
            <h3 className="mb-1 text-sm font-semibold text-slate-900 dark:text-white">Metadata</h3>
            <pre className="overflow-x-auto rounded-lg bg-slate-100 p-3 text-xs dark:bg-slate-800">{JSON.stringify(n.metadata, null, 2)}</pre>
          </div>
        )}
      </div>
    </div>
  );
}