import { AlertTriangle } from 'lucide-react';

import type { MaintenanceRecommendation, MaintenanceStatus } from '../../types/maintenance';
import { Button } from '../ui/Button';

interface Props {
  rec: MaintenanceRecommendation | null;
  target: MaintenanceStatus | null;
  onConfirm: () => void;
  onCancel: () => void;
  loading: boolean;
  error: string | null;
}

export function StatusTransitionModal({ rec, target, onConfirm, onCancel, loading, error }: Props) {
  if (!rec || !target) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-slate-900/50" onClick={onCancel} aria-hidden="true" />
      <div className="relative w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-start gap-3">
          <AlertTriangle className="mt-0.5 h-5 w-5 text-amber-500" />
          <div>
            <h3 className="text-base font-semibold text-slate-900 dark:text-white">Confirm status change</h3>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              {rec.vehicle_identifier} · {rec.component_serial_number ?? rec.component_id}
            </p>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Change status from <strong>{rec.status}</strong> to <strong>{target}</strong>?
            </p>
          </div>
        </div>
        {error && <p className="mt-3 text-sm text-red-600 dark:text-red-400">{error}</p>}
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" size="sm" onClick={onCancel} disabled={loading}>Cancel</Button>
          <Button size="sm" onClick={onConfirm} disabled={loading}>
            {loading ? 'Updating…' : `Confirm ${target}`}
          </Button>
        </div>
      </div>
    </div>
  );
}