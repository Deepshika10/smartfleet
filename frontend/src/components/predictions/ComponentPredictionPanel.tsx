import { useEffect, useState } from 'react';

import { useComponentPrediction } from '../../hooks/useComponentPredictions';
import type { ComponentPredictionResult } from '../../types/componentPredictions';
import { formatNumber } from '../../utils/formatters';
import { Card } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';
import { Loading } from '../ui/Loading';
import { StatusBadge } from '../ui/StatusBadge';

interface ComponentPredictionPanelProps {
  vehicleId: number;
  componentId: number;
  componentType: string;
}

function severityTone(severity: string): 'danger' | 'warning' | 'info' | 'neutral' {
  switch (severity) {
    case 'critical':
    case 'high':
      return 'danger';
    case 'medium':
      return 'warning';
    case 'low':
      return 'info';
    default:
      return 'neutral';
  }
}

export function ComponentPredictionPanel({
  vehicleId,
  componentId,
  componentType,
}: ComponentPredictionPanelProps) {
  const mutation = useComponentPrediction();
  const [result, setResult] = useState<ComponentPredictionResult | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Clearing on selection change ensures results from another component are never shown.
  useEffect(() => {
    setResult(null);
    setErrorMessage(null);
    mutation.reset?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vehicleId, componentId]);

  const run = async () => {
    // Invalidate any previous result before the new request starts.
    setResult(null);
    setErrorMessage(null);
    mutation.reset?.();
    try {
      const res = await mutation.mutateAsync({ vehicleId, componentId });
      setResult(res);
    } catch (e) {
      setErrorMessage(e instanceof Error ? e.message : 'Prediction failed');
    }
  };

  const explanationSummary =
    result && typeof result.explanation.summary === 'string'
      ? result.explanation.summary
      : null;
  const health = result?.details.health_indicator as
    | { value?: number; unit?: string; note?: string }
    | undefined;
  const resistanceHealthPct =
    result &&
    typeof result.details.resistance_health_indicator_pct === 'number' &&
    Number.isFinite(result.details.resistance_health_indicator_pct)
      ? result.details.resistance_health_indicator_pct
      : null;

  const intervalMethod = result?.interval?.method ?? '';
  const noIntervalNeeded = intervalMethod.includes('no_interval_needed');
  const noIntervalMessage = intervalMethod.startsWith('threshold_reached')
    ? 'The configured tread threshold has already been reached; no remaining useful life interval is needed.'
    : intervalMethod.startsWith('service_limit_reached')
      ? 'The configured engine-oil service limit has already been reached; no remaining useful life interval is needed.'
      : intervalMethod.startsWith('resistance_eol_reached')
        ? 'The configured battery end-of-life resistance threshold has already been reached; no remaining useful life interval is needed.'
        : 'The configured threshold has already been reached; no remaining useful life interval is needed.';

  return (
    <div className="space-y-6">
      <Card
        title={`${componentType} prediction`}
        description="On-demand statistical/physics-informed baseline using persisted telemetry only."
      >
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={run}
            disabled={mutation.isPending}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
          >
            {mutation.isPending ? 'Running prediction…' : 'Run prediction'}
          </button>
          {mutation.isPending && <Loading label="Computing prediction…" />}
        </div>
        {errorMessage && (
          <p role="alert" className="mt-3 text-sm text-red-600 dark:text-red-400">
            {errorMessage}
          </p>
        )}
        <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
          Only readings already stored for this vehicle/component are used. Synthetic CSV datasets are for
          testing and demonstration and are never mixed into API telemetry.
        </p>
      </Card>

      {!result && !mutation.isPending && !errorMessage && (
        <EmptyState
          title="No prediction yet"
          description="Run prediction to see RUL, uncertainty, data sufficiency, and explanation."
        />
      )}

      {result && !result.prediction_available && (
        <Card title="Insufficient data">
          <div role="status" className="space-y-2 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge label="Insufficient data" tone="warning" />
              <span className="text-xs text-slate-500 dark:text-slate-400">
                Status: {result.status}
              </span>
            </div>
            <p>No prediction value was produced because this component lacks sufficient valid telemetry.</p>
            {result.reasons.length > 0 && (
              <div>
                <p className="font-medium">Reasons</p>
                <ul className="list-disc pl-5">
                  {result.reasons.map((reason) => (
                    <li key={reason}>{reason}</li>
                  ))}
                </ul>
              </div>
            )}
            {result.quality_flags.length > 0 && (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Quality flags: {result.quality_flags.join(', ')}
              </p>
            )}
          </div>
        </Card>
      )}

      {result && result.prediction_available && (
        <>
          <Card title="Predicted remaining useful life">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span>Status:</span>
              <StatusBadge label={result.status} tone="success" />
            </div>
            <p className="mt-2 text-3xl font-semibold tracking-tight">
              {formatNumber(result.prediction_value, 2)} {result.unit}
            </p>
            {result.interval ? (
              noIntervalNeeded ? (
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{noIntervalMessage}</p>
              ) : (
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
                  {(result.interval.level ? `${Math.round(result.interval.level * 100)}% ` : '')}
                  bootstrap interval: {formatNumber(result.interval.lower, 2)} –{' '}
                  {formatNumber(result.interval.upper, 2)} {result.unit}
                  {result.interval.method && (
                    <span className="ml-1 text-xs text-slate-500 dark:text-slate-400">
                      ({result.interval.method})
                    </span>
                  )}
                </p>
              )
            ) : (
              <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
                No uncertainty interval is available for this prediction.
              </p>
            )}
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              Model: {result.model.name} · version {result.model.version}
            </p>
          </Card>

          {explanationSummary && (
            <Card title="Explanation">
              <p className="text-sm">{explanationSummary}</p>
              {result.assumptions.length > 0 && (
                <ul className="mt-3 list-disc pl-5 text-xs text-slate-500 dark:text-slate-400">
                  {result.assumptions.map((assumption) => (
                    <li key={assumption}>{assumption}</li>
                  ))}
                </ul>
              )}
            </Card>
          )}
        </>
      )}

      {result && resistanceHealthPct !== null && (
        <Card title="Battery health context">
          <div className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
            <p className="font-medium">
              Resistance health indicator: {formatNumber(resistanceHealthPct, 1)}%
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Resistance-based health context; this is NOT capacity-based State of Health (SOH).
              {health?.note ? ` ${health.note}` : ' Capacity measurements are unavailable.'}
            </p>
          </div>
        </Card>
      )}

      {result && result.abnormal_flags.length > 0 && (
        <Card title="Abnormal condition flags">
          <ul className="space-y-2 text-sm">
            {result.abnormal_flags.map((flag) => (
              <li key={`${flag.code}-${flag.metric}`} className="flex flex-wrap items-center gap-2">
                <StatusBadge label={flag.code} tone={severityTone(flag.severity)} />
                <span>{flag.message}</span>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  ({flag.metric}: {formatNumber(flag.value, 2)} vs {formatNumber(flag.threshold, 2)})
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {result && (
        <Card title="Data quality and provenance">
          <div className="space-y-2 text-xs text-slate-500 dark:text-slate-400">
            <p>Data provenance: {result.data_provenance} (synthetic CSV mixing: {String(result.uses_generated_training_data)})</p>
            {result.quality_flags.length > 0 && <p>Quality flags: {result.quality_flags.join(', ')}</p>}
            <p>{result.synthetic_data_caveat}</p>
            <pre className="overflow-x-auto rounded bg-slate-100 p-2 text-[11px] dark:bg-slate-800">
              {JSON.stringify(result.data_sufficiency, null, 2)}
            </pre>
          </div>
        </Card>
      )}
    </div>
  );
}
