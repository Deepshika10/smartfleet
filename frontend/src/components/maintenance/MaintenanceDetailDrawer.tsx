import { X } from 'lucide-react';

import type { MaintenanceRecommendation } from '../../types/maintenance';
import { formatDate, formatNumber } from '../../utils/formatters';

interface Props {
  rec: MaintenanceRecommendation | null;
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

export function MaintenanceDetailDrawer({ rec, onClose }: Props) {
  if (!rec) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-slate-900/50" onClick={onClose} aria-hidden="true" />
      <div className="relative h-full w-full max-w-2xl overflow-y-auto bg-white p-6 shadow-xl dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Maintenance details</h2>
          <button type="button" onClick={onClose} className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800">
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="mt-4 space-y-1 text-sm">
          <p><span className="font-medium">Vehicle:</span> {rec.vehicle_identifier}</p>
          <p><span className="font-medium">Component:</span> {rec.component_serial_number ?? rec.component_id}</p>
          <p><span className="font-medium">Type:</span> {rec.component_type ?? '—'}</p>
          <p><span className="font-medium">Priority:</span> {rec.priority} (rank {rec.priority_rank})</p>
          <p><span className="font-medium">Status:</span> {rec.status}</p>
          <p><span className="font-medium">Health status:</span> {rec.health_status ?? '—'}</p>
          <p><span className="font-medium">Predicted RUL:</span> {rec.predicted_rul_days != null ? `${formatNumber(rec.predicted_rul_days)} days` : '—'}</p>
          <p><span className="font-medium">Failure probability:</span> {rec.failure_probability != null ? formatNumber(rec.failure_probability, 4) : '—'}</p>
          <p><span className="font-medium">Uncertainty:</span> {rec.uncertainty_days != null ? `±${formatNumber(rec.uncertainty_days)} days` : '—'}</p>
          <p><span className="font-medium">Digital Twin:</span> {rec.digital_twin.health_score != null ? `${formatNumber(rec.digital_twin.health_score)} (${rec.digital_twin.status ?? '—'})` : '—'}</p>
          <p><span className="font-medium">Recommended action:</span> {rec.recommended_action}</p>
          <p><span className="font-medium">Maintenance window:</span> {rec.maintenance_window} {rec.window_upper_days != null ? `(${rec.window_upper_days} days)` : ''}</p>
          <p><span className="font-medium">Confidence:</span> {rec.confidence ?? '—'}</p>
          <p><span className="font-medium">Stale:</span> {rec.stale_assessment ? `Yes (${rec.stale_reason ?? ''})` : 'No'}</p>
          <p><span className="font-medium">Freshness:</span> {rec.freshness_seconds != null ? `${rec.freshness_seconds}s` : '—'}</p>
          <p><span className="font-medium">Assessment ID:</span> {rec.assessment_id ?? '—'}</p>
          <p><span className="font-medium">Run ID:</span> {rec.run_id}</p>
          <p><span className="font-medium">Created:</span> {formatDate(rec.created_at)}</p>
          <p><span className="font-medium">Updated:</span> {formatDate(rec.status_updated_at)}</p>
        </div>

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

        {rec.data_gaps.length > 0 && (
          <Section title="Data gaps">
            <ul className="list-disc space-y-1 pl-5">
              {rec.data_gaps.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          </Section>
        )}

        {rec.conflicts.length > 0 && (
          <Section title="Conflicts">
            <ul className="list-disc space-y-1 pl-5">
              {rec.conflicts.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          </Section>
        )}

        {rec.flags.length > 0 && (
          <Section title="Flags">
            <ul className="list-disc space-y-1 pl-5">
              {rec.flags.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          </Section>
        )}

        <Section title="Disclaimer">
          <p className="text-xs">{rec.disclaimer}</p>
        </Section>
      </div>
    </div>
  );
}