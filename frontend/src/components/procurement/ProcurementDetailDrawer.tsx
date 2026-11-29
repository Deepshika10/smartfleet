import { X } from 'lucide-react';

import type { ProcurementRequest } from '../../types/procurement';
import { formatDate, formatNumber } from '../../utils/formatters';

interface Props {
  rec: ProcurementRequest | null;
  onClose: () => void;
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mt-4">
      <h3 className="mb-1 text-sm font-semibold text-slate-900 dark:text-white">{title}</h3>
      <div className="text-sm text-slate-600 dark:text-slate-300">{children}</div>
    </div>
  );
}

export function ProcurementDetailDrawer({ rec, onClose }: Props) {
  if (!rec) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-slate-900/50" onClick={onClose} aria-hidden="true" />
      <div className="relative h-full w-full max-w-2xl overflow-y-auto bg-white p-6 shadow-xl dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Procurement request details</h2>
          <button type="button" onClick={onClose} className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800">
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="mt-4 space-y-1 text-sm">
          <p><span className="font-medium">Request ID:</span> {rec.request_id}</p>
          <p><span className="font-medium">Vehicle:</span> {rec.vehicle_identifier}</p>
          <p><span className="font-medium">Component:</span> {rec.component_serial_number ?? rec.component_id}</p>
          <p><span className="font-medium">Type:</span> {rec.component_type ?? '—'}</p>
          <p><span className="font-medium">Priority:</span> {rec.maintenance_priority}</p>
          <p><span className="font-medium">Vendor:</span> {rec.selected_vendor_name ?? '—'} ({rec.selected_vendor_id ?? '—'})</p>
          <p><span className="font-medium">Quantity:</span> {rec.quantity}</p>
          <p><span className="font-medium">Unit price:</span> {rec.currency} {formatNumber(rec.unit_price)}</p>
          <p><span className="font-medium">Total:</span> {rec.currency} {formatNumber(rec.total_estimated_cost)}</p>
          <p><span className="font-medium">Delivery (days):</span> {rec.estimated_delivery_days ?? '—'}</p>
          <p><span className="font-medium">Status:</span> {rec.status}</p>
          <p><span className="font-medium">Stale assessment:</span> {rec.stale_assessment ? 'Yes' : 'No'}</p>
          <p><span className="font-medium">Stale vendor:</span> {rec.stale_vendor_recommendation ? 'Yes' : 'No'}</p>
          <p><span className="font-medium">Confidence:</span> {rec.confidence ?? '—'}</p>
          <p><span className="font-medium">Created:</span> {formatDate(rec.created_at)}</p>
          <p><span className="font-medium">Updated:</span> {formatDate(rec.status_updated_at)}</p>
        </div>

        <Section title="Justification">
          <p>{rec.justification}</p>
        </Section>
        <Section title="Reasoning">
          <p>{rec.reasoning}</p>
        </Section>

        {rec.evidence.length > 0 && (
          <Section title="Evidence">
            <ul className="list-disc space-y-1 pl-5">
              {rec.evidence.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          </Section>
        )}

        {rec.audit_events.length > 0 && (
          <Section title="Audit history">
            <ul className="space-y-2">
              {rec.audit_events.map((e) => (
                <li key={e.id} className="rounded-lg border border-slate-200 p-2 text-xs dark:border-slate-800">
                  <div className="font-medium">{e.event_type}: {e.old_status ?? '—'} → {e.new_status ?? '—'}</div>
                  <div className="text-slate-500 dark:text-slate-400">{e.reason ?? '—'} · {e.actor ?? '—'} · {formatDate(e.created_at)}</div>
                </li>
              ))}
            </ul>
          </Section>
        )}

        <Section title="Disclaimer">
          <p className="text-xs">Simulated procurement request only. Not a purchase order, payment, or external vendor commitment.</p>
        </Section>
      </div>
    </div>
  );
}