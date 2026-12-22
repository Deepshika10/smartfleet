import type { DigitalTwin } from '../../types/api';
import { formatDate, formatNumber } from '../../utils/formatters';
import { humanizeMetric } from '../../utils/health';
import { Card } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';
import { Loading } from '../ui/Loading';

interface ComponentHistoryTrendProps {
  states: DigitalTwin[] | undefined;
  isLoading: boolean;
  isError: boolean;
  componentType?: string | null;
  onRetry?: () => void;
}

interface SeriesPoint {
  value: number;
  timestamp: string | null;
}

interface Series {
  points: SeriesPoint[];
  label: string;
  unit: string;
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

/**
 * Build the most honest available series from Digital Twin history.
 *
 * Preference order:
 * 1. The component's native degradation metric (read from the persisted
 *    telemetry snapshot) so labels/units are component-specific.
 * 2. Health score (unitless, /100) when the metric is unavailable.
 *
 * Only finite points are plotted; missing values create gaps rather than
 * fabricated zeros.
 */
function buildSeries(states: DigitalTwin[]): Series {
  const ordered = [...states].reverse(); // API returns newest first

  const metricState = ordered.find(
    (state) => state.degradation?.available && state.degradation.metric,
  );
  if (metricState && metricState.degradation) {
    const metric = metricState.degradation.metric as string;
    const unit = metricState.degradation.unit ?? '';
    const points = ordered
      .map((state) => {
        const raw = state.telemetry?.[metric];
        if (!isFiniteNumber(raw)) return null;
        return { value: raw, timestamp: state.last_updated };
      })
      .filter((point): point is SeriesPoint => point !== null);
    if (points.length >= 2) {
      return { points, label: humanizeMetric(metric), unit };
    }
  }

  const healthPoints = ordered
    .filter((state) => isFiniteNumber(state.health_score))
    .map((state) => ({ value: state.health_score as number, timestamp: state.last_updated }));
  if (healthPoints.length >= 2) {
    return { points: healthPoints, label: 'Health score (/100)', unit: '/100' };
  }

  return { points: [], label: '', unit: '' };
}

export function ComponentHistoryTrend({
  states,
  isLoading,
  isError,
  componentType,
  onRetry,
}: ComponentHistoryTrendProps) {
  const title = `Degradation trend${componentType ? ` — ${componentType}` : ''}`;

  if (isLoading) {
    return (
      <Card title={title}>
        <Loading label="Loading history…" />
      </Card>
    );
  }

  if (isError) {
    return (
      <Card title={title}>
        <EmptyState title="History unavailable" description="Could not retrieve Digital Twin history for this component." />
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-3 rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700"
          >
            Retry
          </button>
        )}
      </Card>
    );
  }

  if (!states || states.length === 0) {
    return (
      <Card title={title}>
        <EmptyState title="No history yet" description="No Digital Twin states have been recorded for this component." />
      </Card>
    );
  }

  const series = buildSeries(states);
  if (series.points.length < 2) {
    return (
      <Card title={title}>
        <EmptyState
          title="Not enough history to plot a trend"
          description="At least two Digital Twin states with a finite value are required."
        />
      </Card>
    );
  }

  const values = series.points.map((point) => point.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min === 0 ? 1 : max - min;
  const width = 360;
  const height = 160;
  const padX = 48;
  const padY = 16;
  const plotWidth = width - padX - 16;
  const plotHeight = height - padY * 2;

  const coords = series.points.map((point, index) => {
    const x = padX + (index / (series.points.length - 1)) * plotWidth;
    const y = padY + (1 - (point.value - min) / range) * plotHeight;
    return { x, y, point };
  });
  const path = coords.map((c) => `${c.x},${c.y}`).join(' ');
  const first = series.points[0];
  const last = series.points[series.points.length - 1];

  return (
    <Card title={title} description="Plotted from persisted Digital Twin history. Missing values are not filled in.">
      <figure>
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-40 w-full"
          role="img"
          aria-label={`${series.label} trend with ${series.points.length} points`}
        >
          <line x1={padX} y1={padY} x2={padX} y2={padY + plotHeight} className="stroke-slate-300 dark:stroke-slate-700" />
          <line x1={padX} y1={padY + plotHeight} x2={width - 16} y2={padY + plotHeight} className="stroke-slate-300 dark:stroke-slate-700" />
          <text x={padX - 6} y={padY + 4} textAnchor="end" className="fill-slate-500 text-[10px]">
            {formatNumber(max, 2)}
          </text>
          <text x={padX - 6} y={padY + plotHeight} textAnchor="end" className="fill-slate-500 text-[10px]">
            {formatNumber(min, 2)}
          </text>
          <polyline
            points={path}
            fill="none"
            className="stroke-slate-700 dark:stroke-slate-200"
            strokeWidth={2}
          />
          {coords.map((c, index) => (
            <circle
              key={`${c.point.timestamp ?? 'point'}-${index}`}
              cx={c.x}
              cy={c.y}
              r={3}
              className="fill-slate-700 dark:fill-slate-200"
            >
              <title>
                {formatDate(c.point.timestamp)}: {formatNumber(c.point.value, 2)} {series.unit}
              </title>
            </circle>
          ))}
        </svg>
        <figcaption className="mt-1 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
          <span>
            {series.label}
          </span>
          <span>
            {formatDate(first.timestamp)} → {formatDate(last.timestamp)}
          </span>
        </figcaption>
      </figure>
    </Card>
  );
}
