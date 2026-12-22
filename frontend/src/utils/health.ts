import type { AbnormalFlag, DegradationInfo, HealthIndicator } from '../types/api';
import { formatNumber } from './formatters';

export type Tone = 'neutral' | 'success' | 'warning' | 'danger' | 'info';

/** Maps Stage 1 health statuses (and legacy twin statuses) to badge tones. */
export function healthTone(status: string | null | undefined): Tone {
  switch ((status ?? '').toUpperCase()) {
    case 'HEALTHY':
    case 'GOOD':
    case 'OK':
      return 'success';
    case 'WARNING':
    case 'INSUFFICIENT_DATA':
      return 'warning';
    case 'CRITICAL':
      return 'danger';
    default:
      return 'neutral';
  }
}

export function healthStatusLabel(status: string | null | undefined): string {
  if (!status) return 'Unknown';
  if (status === 'INSUFFICIENT_DATA') return 'Insufficient data';
  return status;
}

/** Human-readable label for a metric/indicator key. */
export function humanizeMetric(name: string | null | undefined): string {
  if (!name) return 'Metric';
  const unitSuffixes: Array<[string, string]> = [
    ['_pct', '%'],
    ['_mm', 'mm'],
    ['_cst', 'cSt'],
    ['_bar', 'bar'],
    ['_mohm', 'mΩ'],
    ['_v', 'V'],
    ['_c', '°C'],
  ];
  let base = name;
  let suffix = '';
  for (const [ending, unit] of unitSuffixes) {
    if (base.endsWith(ending)) {
      base = base.slice(0, -ending.length);
      suffix = ` (${unit})`;
      break;
    }
  }
  const words = base
    .split('_')
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1));
  return `${words.join(' ')}${suffix}`.trim();
}

export function formatMetric(value: number | null | undefined, unit?: string | null, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  return unit ? `${formatNumber(value, digits)} ${unit}` : formatNumber(value, digits);
}

export function degradationLabel(degradation: DegradationInfo | null | undefined): string {
  if (!degradation || !degradation.available) return 'Not available';
  return formatMetric(degradation.value, degradation.unit, 4);
}

/** Short human summary for an indicator's value. */
export function indicatorValueLabel(indicator: HealthIndicator): string {
  const value = typeof indicator.value === 'number' ? indicator.value : null;
  return formatMetric(value, indicator.unit ?? null, 2);
}

export function indicatorLabel(indicator: HealthIndicator): string {
  return humanizeMetric(indicator.name);
}

export function flagTone(flag: AbnormalFlag): Tone {
  switch ((flag.severity ?? '').toLowerCase()) {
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
