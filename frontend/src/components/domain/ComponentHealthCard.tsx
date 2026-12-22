import { AlertTriangle, CheckCircle2, CircleSlash } from 'lucide-react';

import type { DigitalTwinOverviewComponent } from '../../types/api';
import { formatDate } from '../../utils/formatters';
import {
  flagTone,
  formatMetric,
  healthStatusLabel,
  healthTone,
  humanizeMetric,
  indicatorLabel,
  indicatorValueLabel,
} from '../../utils/health';
import { Card } from '../ui/Card';
import { StatusBadge } from '../ui/StatusBadge';

interface ComponentHealthCardProps {
  entry: DigitalTwinOverviewComponent;
  selected?: boolean;
  onSelect?: (componentId: number) => void;
}

/**
 * Reusable per-component health card used by the unified fleet dashboard.
 *
 * Handles every component type identically: nullable health scores/confidence,
 * component-specific degradation units, health indicators, abnormal flags,
 * missing Digital Twin state and insufficient telemetry. Never fabricates a
 * zero score or a trend.
 */
export function ComponentHealthCard({ entry, selected = false, onSelect }: ComponentHealthCardProps) {
  const status = entry.health_status ?? entry.status ?? null;
  const insufficient = status === 'INSUFFICIENT_DATA' || !entry.has_state;
  const score = entry.health_score;
  const degradation = entry.degradation;
  const indicators = entry.health_indicators ?? [];
  const flags = entry.abnormal_flags ?? [];

  const activate = () => onSelect?.(entry.component_id);
  const interactive = Boolean(onSelect);

  return (
    <Card
      className={
        selected
          ? 'h-full cursor-pointer border-slate-400 ring-1 ring-slate-400 dark:border-slate-500 dark:ring-slate-500'
          : interactive
            ? 'h-full cursor-pointer transition hover:border-slate-300 dark:hover:border-slate-700'
            : 'h-full'
      }
      role={interactive ? 'button' : undefined}
      tabIndex={interactive ? 0 : undefined}
      aria-pressed={interactive ? selected : undefined}
      onClick={activate}
      onKeyDown={(event) => {
        if (!interactive) return;
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          activate();
        }
      }}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="truncate text-sm font-semibold text-slate-900 dark:text-white">
            {entry.component_type}
          </h3>
          {entry.component_serial_number && (
            <p className="truncate text-xs text-slate-500 dark:text-slate-400">
              {entry.component_serial_number}
            </p>
          )}
        </div>
        <StatusBadge label={healthStatusLabel(status)} tone={healthTone(status)} />
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-x-3 gap-y-3 text-sm">
        <div>
          <dt className="text-xs text-slate-500 dark:text-slate-400">Health score</dt>
          <dd className="font-medium">
            {score === null || score === undefined ? (
              <span className="text-slate-500 dark:text-slate-400">Not available</span>
            ) : (
              formatMetric(score, null, 1)
            )}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500 dark:text-slate-400">Confidence</dt>
          <dd className="font-medium">
            {entry.health_confidence ?? (
              <span className="text-slate-500 dark:text-slate-400">Not available</span>
            )}
          </dd>
        </div>
        <div className="col-span-2">
          <dt className="text-xs text-slate-500 dark:text-slate-400">Degradation</dt>
          <dd className="font-medium">
            {degradation?.available ? (
              <>
                {formatMetric(degradation.value, null, 4)} {degradation.unit}
                {degradation.metric && (
                  <span className="ml-1 text-xs font-normal text-slate-500 dark:text-slate-400">
                    ({humanizeMetric(degradation.metric)})
                  </span>
                )}
              </>
            ) : (
              <span className="text-slate-500 dark:text-slate-400">Not available</span>
            )}
          </dd>
        </div>
      </dl>

      {indicators.length > 0 && (
        <div className="mt-4">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Health indicators</p>
          <ul className="mt-1 space-y-1 text-xs">
            {indicators.slice(0, 3).map((indicator, index) => (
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
          {flags.slice(0, 3).map((flag, index) => (
            <li key={`${flag.code}-${index}`} className="flex items-start gap-1.5">
              <StatusBadge label={flag.code} tone={flagTone(flag)} />
              {flag.message && (
                <span className="text-slate-600 dark:text-slate-300">{flag.message}</span>
              )}
            </li>
          ))}
        </ul>
      )}

      <div className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
        {!entry.has_state ? (
          <span className="flex items-center gap-1.5">
            <CircleSlash className="h-3.5 w-3.5" /> No Digital Twin state
          </span>
        ) : insufficient ? (
          <span className="flex items-center gap-1.5 text-amber-600 dark:text-amber-400">
            <AlertTriangle className="h-3.5 w-3.5" /> Insufficient telemetry for a health score
          </span>
        ) : (
          <span className="flex items-center gap-1.5">
            <CheckCircle2 className="h-3.5 w-3.5" /> State available
          </span>
        )}
        {entry.has_state && !insufficient && (
          <span className="mt-1 block">Last updated {formatDate(entry.last_updated)}</span>
        )}
      </div>
    </Card>
  );
}
