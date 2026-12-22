import { AlertTriangle, RefreshCw } from 'lucide-react';

import type { DigitalTwin, DigitalTwinError } from '../../types/api';
import { isDigitalTwinError } from '../../types/api';
import { formatDate, formatNumber, isStale } from '../../utils/formatters';
import { getComponentMeta } from '../../utils/componentMeta';
import {
  flagTone,
  formatMetric,
  healthStatusLabel,
  healthTone,
  indicatorLabel,
  indicatorValueLabel,
} from '../../utils/health';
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

  const twin = data as DigitalTwin;
  const stale = isStale(twin.last_updated);
  const status = twin.health_status ?? twin.status;
  const degradation = twin.degradation;
  const indicators = twin.health_indicators ?? [];
  const flags = twin.abnormal_flags ?? [];
  const componentType = twin.component_type ?? 'Brake Pad';
  const isBrakePad = componentType === 'Brake Pad';
  const meta = getComponentMeta(componentType);
  const telemetry = twin.telemetry ?? {};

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
        <StatusBadge label={healthStatusLabel(status)} tone={healthTone(status)} />
        {twin.health_confidence && (
          <span className="text-xs text-slate-500 dark:text-slate-400">
            Confidence: {twin.health_confidence}
          </span>
        )}
        {stale && (
          <span className="inline-flex items-center gap-1 text-xs text-amber-600 dark:text-amber-400">
            <AlertTriangle className="h-3.5 w-3.5" /> Stale
          </span>
        )}
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Health score</dt>
          <dd className="font-medium">
            {twin.health_score === null || twin.health_score === undefined
              ? 'Not available'
              : formatNumber(twin.health_score)}
          </dd>
        </div>
        <div>
          <dt className="text-slate-500 dark:text-slate-400">Degradation</dt>
          <dd className="font-medium">
            {degradation?.available
              ? `${formatMetric(degradation.value, degradation.unit, 4)} (${degradation.metric})`
              : twin.degradation_rate !== null && twin.degradation_rate !== undefined
                ? `${formatNumber(twin.degradation_rate, 4)} mm/km`
                : 'Not available'}
          </dd>
        </div>
        {isBrakePad ? (
          <>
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
          </>
        ) : (
          meta.displayFields.map((field) => {
            const raw = telemetry[field.key];
            const display =
              typeof raw === 'string'
                ? raw || '—'
                : `${formatNumber(typeof raw === 'number' ? raw : null, field.digits)}${field.unit ? ` ${field.unit}` : ''}`;
            return (
              <div key={field.key}>
                <dt className="text-slate-500 dark:text-slate-400">{field.label}</dt>
                <dd className="font-medium">{display}</dd>
              </div>
            );
          })
        )}
      </dl>

      {indicators.length > 0 && (
        <div className="mt-4">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Health indicators</p>
          <ul className="mt-1 space-y-1 text-xs">
            {indicators.map((indicator, index) => (
              <li key={`${indicator.name ?? 'indicator'}-${index}`} className="flex justify-between gap-2">
                <span className="text-slate-600 dark:text-slate-300">{indicatorLabel(indicator)}</span>
                <span className="font-medium">{indicatorValueLabel(indicator)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {flags.length > 0 && (
        <ul className="mt-4 space-y-1 text-xs" aria-label="Abnormal warnings">
          {flags.map((flag, index) => (
            <li key={`${flag.code}-${index}`} className="flex items-start gap-1.5">
              <StatusBadge label={flag.code} tone={flagTone(flag)} />
              {flag.message && <span className="text-slate-600 dark:text-slate-300">{flag.message}</span>}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
