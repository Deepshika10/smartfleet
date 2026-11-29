import { Eye } from 'lucide-react';

import type { MaintenanceRecommendation } from '../../types/maintenance';
import { StatusBadge } from '../ui/StatusBadge';

interface MaintenanceTableProps {
  items: MaintenanceRecommendation[];
  onView: (rec: MaintenanceRecommendation) => void;
  onAction: (rec: MaintenanceRecommendation, status: 'APPROVED' | 'COMPLETED' | 'CANCELLED') => void;
}

const priorityTone = (p: string) => {
  switch (p) {
    case 'URGENT': return 'danger' as const;
    case 'HIGH': return 'warning' as const;
    case 'MEDIUM': return 'info' as const;
    case 'LOW': return 'success' as const;
    default: return 'neutral' as const;
  }
};

const statusTone = (s: string) => {
  switch (s) {
    case 'APPROVED': return 'success' as const;
    case 'COMPLETED': return 'info' as const;
    case 'CANCELLED': return 'neutral' as const;
    default: return 'warning' as const;
  }
};

export function MaintenanceTable({ items, onView, onAction }: MaintenanceTableProps) {
  if (items.length === 0) return null;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
          <tr>
            <th className="pb-2">Rank</th>
            <th className="pb-2">Vehicle</th>
            <th className="pb-2">Component</th>
            <th className="pb-2">Priority</th>
            <th className="pb-2">Health</th>
            <th className="pb-2">RUL</th>
            <th className="pb-2">Window</th>
            <th className="pb-2">Status</th>
            <th className="pb-2">Stale</th>
            <th className="pb-2">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
          {items.map((r) => (
            <tr key={r.recommendation_id}>
              <td className="py-2">{r.rank_position ?? '—'}</td>
              <td className="py-2 font-medium">{r.vehicle_identifier}</td>
              <td className="py-2">{r.component_serial_number ?? r.component_id}</td>
              <td className="py-2"><StatusBadge label={r.priority} tone={priorityTone(r.priority)} /></td>
              <td className="py-2">{r.health_status ?? '—'}</td>
              <td className="py-2">{r.predicted_rul_days != null ? r.predicted_rul_days.toFixed(1) : '—'}</td>
              <td className="py-2">{r.maintenance_window}</td>
              <td className="py-2"><StatusBadge label={r.status} tone={statusTone(r.status)} /></td>
              <td className="py-2">{r.stale_assessment ? 'Yes' : 'No'}</td>
              <td className="py-2">
                <div className="flex items-center gap-1">
                  <button type="button" onClick={() => onView(r)} className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800" aria-label="View details">
                    <Eye className="h-4 w-4" />
                  </button>
                  {r.status === 'PENDING' && (
                    <>
                      <button type="button" onClick={() => onAction(r, 'APPROVED')} className="rounded px-2 py-1 text-xs text-emerald-600 hover:bg-emerald-50 dark:text-emerald-400 dark:hover:bg-emerald-950/40">Approve</button>
                      <button type="button" onClick={() => onAction(r, 'COMPLETED')} className="rounded px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 dark:text-blue-400 dark:hover:bg-blue-950/40">Complete</button>
                      <button type="button" onClick={() => onAction(r, 'CANCELLED')} className="rounded px-2 py-1 text-xs text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40">Cancel</button>
                    </>
                  )}
                  {r.status === 'APPROVED' && (
                    <>
                      <button type="button" onClick={() => onAction(r, 'COMPLETED')} className="rounded px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 dark:text-blue-400 dark:hover:bg-blue-950/40">Complete</button>
                      <button type="button" onClick={() => onAction(r, 'CANCELLED')} className="rounded px-2 py-1 text-xs text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40">Cancel</button>
                    </>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}