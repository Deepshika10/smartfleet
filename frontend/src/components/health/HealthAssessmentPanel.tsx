import { useEffect, useState } from 'react';

import { useRunHealthAssessment } from '../../hooks/useHealthAssessment';
import type { HealthAssessmentResult } from '../../types/healthAssessment';
import { rulUnitLabel } from '../../types/healthAssessment';
import { formatNumber } from '../../utils/formatters';
import {
  flagTone,
  formatMetric,
  healthStatusLabel,
  healthTone,
  indicatorLabel,
  indicatorValueLabel,
} from '../../utils/health';
import { Card } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';
import { Loading } from '../ui/Loading';
import { StatusBadge } from '../ui/StatusBadge';

interface HealthAssessmentPanelProps {
  vehicleId: number;
  componentId: number;
  componentType: string;
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

/**
 * Runs and displays a generalized health assessment.
 *
 * Supports both response contracts: legacy Brake Pad (``predicted_rul_days``)
 * and Tire / Engine Oil / Battery (``predicted_rul`` + ``predicted_rul_unit``).
 * Unavailable predictions, uncertainty and confidence render as "Not
 * available" rather than zero.
 */
export function HealthAssessmentPanel({
  vehicleId,
  componentId,
  componentType,
}: HealthAssessmentPanelProps) {
  const mutation = useRunHealthAssessment();
  const [result, setResult] = useState<HealthAssessmentResult | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Never show a previous component's assessment after the selection changes.
  useEffect(() => {
    setResult(null);
    setErrorMessage(null);
    mutation.reset?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vehicleId, componentId]);

  const run = async () => {
    setResult(null);
    setErrorMessage(null);
    mutation.reset?.();
    try {
      setResult(await mutation.mutateAsync({ vehicleId, componentId }));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Health assessment failed');
    }
  };

  const healthStatus = result?.health_status ?? result?.health?.health_status ?? null;
  const healthScore = result?.health?.health_score ?? null;
  const confidence = result?.confidence ?? result?.health?.confidence ?? null;
  const predictedRul = result?.predicted_rul ?? result?.predicted_rul_days ?? null;
  const rulUnit =
    result?.predicted_rul_unit ??
    (result?.predicted_rul_days !== null && result?.predicted_rul_days !== undefined
      ? 'days'
      : null);
  const interval = result?.rul_interval;
  const hasInterval =
    interval && isFiniteNumber(interval.lower) && isFiniteNumber(interval.upper);
  const degradation = result?.degradation ?? null;
  const indicators = result?.health_indicators ?? result?.health?.health_indicators ?? [];
  const flags = result?.abnormal_flags ?? result?.health?.abnormal_flags ?? [];
  const qualityFlags = result?.quality_flags ?? result?.health?.quality_flags ?? [];
  const dataGaps = result?.data_gaps ?? [];
  const insufficient = healthStatus === 'INSUFFICIENT_DATA';

  const batteryIndicator = indicators.find(
    (indicator) => indicator.name === 'resistance_health_indicator_pct',
  );

  return (
    <div className="space-y-4">
      <Card title={`${componentType} health assessment`} description="Computed from persisted telemetry only.">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={run}
            disabled={mutation.isPending}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
          >
            {mutation.isPending ? 'Assessing…' : 'Run health assessment'}
          </button>
          {mutation.isPending && <Loading label="Computing health…" />}
        </div>
        {errorMessage && (
          <p role="alert" className="mt-3 text-sm text-red-600 dark:text-red-400">
            {errorMessage}
          </p>
        )}
        <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
          Missing telemetry produces an INSUFFICIENT_DATA assessment, never a fabricated score.
        </p>
      </Card>

      {!result && !mutation.isPending && !errorMessage && (
        <EmptyState
          title="No health assessment yet"
          description="Run the assessment to see health status, native RUL units and confidence."
        />
      )}

      {result && (
        <Card title="Assessment result" description={result.summary ?? undefined}>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge label={healthStatusLabel(healthStatus)} tone={healthTone(healthStatus)} />
            {insufficient && (
              <span className="text-xs text-amber-600 dark:text-amber-400">
                Insufficient telemetry for a reliable score
              </span>
            )}
          </div>

          <dl className="mt-4 grid grid-cols-2 gap-x-3 gap-y-3 text-sm">
            <div>
              <dt className="text-xs text-slate-500 dark:text-slate-400">Health score</dt>
              <dd className="font-medium">{formatMetric(healthScore, null, 1)}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500 dark:text-slate-400">Confidence</dt>
              <dd className="font-medium">{confidence ?? 'Not available'}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500 dark:text-slate-400">Predicted RUL</dt>
              <dd className="font-medium">
                {predictedRul === null || predictedRul === undefined ? (
                  <span className="text-slate-500 dark:text-slate-400">Prediction unavailable</span>
                ) : (
                  <>
                    {formatNumber(predictedRul, 2)} {rulUnitLabel(rulUnit)}
                  </>
                )}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500 dark:text-slate-400">Uncertainty</dt>
              <dd className="font-medium">
                {hasInterval ? (
                  <>
                    {formatNumber(interval.lower, 2)} – {formatNumber(interval.upper, 2)}{' '}
                    {rulUnitLabel(rulUnit)}
                  </>
                ) : (
                  <span className="text-slate-500 dark:text-slate-400">Not available</span>
                )}
              </dd>
            </div>
            <div className="col-span-2">
              <dt className="text-xs text-slate-500 dark:text-slate-400">Degradation</dt>
              <dd className="font-medium">
                {degradation?.available ? (
                  <>
                    {formatMetric(degradation.value, degradation.unit, 4)}
                    {degradation.metric && (
                      <span className="ml-1 text-xs font-normal text-slate-500 dark:text-slate-400">
                        ({degradation.metric})
                      </span>
                    )}
                  </>
                ) : (
                  <span className="text-slate-500 dark:text-slate-400">Not available</span>
                )}
              </dd>
            </div>
          </dl>

          {componentType === 'Battery' && batteryIndicator && (
            <div className="mt-4 rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
              <p className="font-medium">Resistance health: {indicatorValueLabel(batteryIndicator)}</p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                {batteryIndicator.note ??
                  'Resistance-based health context; this is NOT capacity-based State of Health (SOH).'}
              </p>
            </div>
          )}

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

          {(qualityFlags.length > 0 || dataGaps.length > 0) && (
            <div className="mt-4 space-y-1 text-xs text-slate-500 dark:text-slate-400">
              {qualityFlags.length > 0 && <p>Quality flags: {qualityFlags.join(', ')}</p>}
              {dataGaps.length > 0 && <p>Data gaps: {dataGaps.join(', ')}</p>}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
