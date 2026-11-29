import { AlertTriangle, RefreshCw } from 'lucide-react';

import type { DigitalTwin, DigitalTwinError } from '../../types/api';
import { isDigitalTwinError } from '../../types/api';
import { formatDate, formatNumber, isStale } from '../../utils/formatters';
import { Button } from '../ui/Button';
import { Card } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';
import { Loading } from '../ui/Loading';
import { StatusBadge } from '../ui/StatusBadge';

interface DigitalTwinCardProps {
  data: DigitalTwin | DigitalTwinError | undefined;
  isLoading: boolean;
  isError: boolean;
  onRetry: () => void;
  onRefresh: () => void;
  refreshing: boolean;
}

export function DigitalTwinCard({ data, isLoading, isError, onRetry, onRefresh, refreshing }: DigitalTwinCardProps) {
  if (isLoading) return <Card title="Digital Twin"><Loading label="Loading twin state…" /></Card>;
  if (isError) {
    return (
      <Card title="Digital Twin">
        <EmptyState title="Failed to load" description="Could not retrieve Digital Twin state." />
        <div className="mt-3">
          <Button variant="secondary" size="sm" onClick={onRetry}>Retry</Button>
        </div>
      </Card>
    );
  }
  if (!data || isDigitalTwinError(data)) {
    return (
      <Card title="Digital Twin">
        <EmptyState title="No Digital Twin state" description="Run the Digital Twin update to create a state for this component." />
      </Card>
    );
  }

  const stale = isStale(data.last_updated);
  const twin = data as DigitalTwin;

  return (
    <Card
      title="Digital Twin"
      description={`Last updated ${formatDate(twin.last_updated)}`}
      actions={
        <Button variant="secondary" size="sm" onClick={onRefresh} disabled={refreshing}>
          <RefreshCw className={refreshing ? 'h-4 w-4 animate-spin' : 'h-4 w-4'} />
          Refresh
        </Button>
      }
    >
      <div className="mb-3 flex items-center gap-2">
        <StatusBadge
          label={twin.status}
          tone={twin.status === 'CRITICAL' ? 'danger' : twin.status === 'WARNING' ? 'warning' : twin.status === 'HEALTHY' ? 'success' : 'neutral'}
        />
        {stale && (
          <span className="inline-flex items-center gap-1 text-xs text-amber-600 dark:text-amber-400">
            <AlertTriangle className="h-3.5 w-3.5" /> Stale
          </span>
        )}
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Health score</dt>
          <dd className="font-medium">{formatNumber(twin.health_score)}</dd>
        </div>
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Degradation rate</dt>
          <dd className="font-medium">{formatNumber(twin.degradation_rate, 4)} mm/km</dd>
        </div>
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Temperature</dt>
          <dd className="font-medium">{formatNumber(twin.temperature)} °C</dd>
        </div>
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Thickness</dt>
          <dd className="font-medium">{formatNumber(twin.thickness)} mm</dd>
        </div>
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Braking frequency</dt>
          <dd className="font-medium">{formatNumber(twin.braking_frequency, 0)}</dd>
        </div>
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Mileage</dt>
          <dd className="font-medium">{formatNumber(twin.mileage, 0)} km</dd>
        </div>
      </dl>
    </Card>
  );
}