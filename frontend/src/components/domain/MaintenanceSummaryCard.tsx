import type { MaintenanceRecommendation } from '../../types/maintenance';
import { formatDate, formatNumber } from '../../utils/formatters';
import { Card } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';
import { Loading } from '../ui/Loading';
import { StatusBadge } from '../ui/StatusBadge';

interface MaintenanceSummaryCardProps {
  recommendation: MaintenanceRecommendation | null;
  isLoading: boolean;
  isError: boolean;
}

export function MaintenanceSummaryCard({ recommendation, isLoading, isError }: MaintenanceSummaryCardProps) {
  if (isLoading) return <Card title="Maintenance"><Loading label="Loading maintenance…" /></Card>;
  if (isError) {
    return (
      <Card title="Maintenance">
        <EmptyState title="Failed to load" description="Could not retrieve maintenance schedule." />
      </Card>
    );
  }
  if (!recommendation) {
    return (
      <Card title="Maintenance">
        <EmptyState title="No maintenance recommendation" description="Run the maintenance schedule to generate recommendations for this component." />
      </Card>
    );
  }

  const r = recommendation;
  const tone =
    r.priority === 'URGENT'
      ? 'danger'
      : r.priority === 'HIGH'
      ? 'warning'
      : r.priority === 'MEDIUM'
      ? 'info'
      : 'success';

  return (
    <Card title="Maintenance" description={`Updated ${formatDate(r.created_at)}`}>
      <div className="mb-3 flex items-center gap-2">
        <StatusBadge label={r.priority} tone={tone} />
        {r.stale_assessment && <StatusBadge label="Stale" tone="warning" />}
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Health status</dt>
          <dd className="font-medium">{r.health_status ?? '—'}</dd>
        </div>
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Confidence</dt>
          <dd className="font-medium">{r.confidence ?? '—'}</dd>
        </div>
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Predicted RUL</dt>
          <dd className="font-medium">{r.predicted_rul_days != null ? `${formatNumber(r.predicted_rul_days)} days` : '—'}</dd>
        </div>
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Failure probability</dt>
          <dd className="font-medium">{r.failure_probability != null ? formatNumber(r.failure_probability, 4) : '—'}</dd>
        </div>
        <div className="col-span-2">
          <dt className="text-slate-500 dark:text-slate-400">Recommended action</dt>
          <dd className="font-medium">{r.recommended_action ?? '—'}</dd>
        </div>
        <div className="col-span-2">
          <dt className="text-slate-500 dark:text-slate-400">Maintenance window</dt>
          <dd className="font-medium">{r.maintenance_window ?? '—'}</dd>
        </div>
      </dl>
    </Card>
  );
}