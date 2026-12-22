import { formatNumber } from '../../utils/formatters';
import type { SensorReading } from '../../api/sensorReadings';

interface TelemetrySparklinesProps {
  readings: SensorReading[];
  /** Metrics plotted; keys must resolve to numeric readings (non-numeric values are skipped). */
  metrics?: Array<{ key: string; label: string; unit: string; color: string }>;
}

const DEFAULT_METRICS = [
  { key: 'temperature', label: 'Temperature', unit: '°C', color: 'stroke-amber-500' },
  { key: 'braking_frequency', label: 'Braking frequency', unit: '', color: 'stroke-blue-500' },
  { key: 'mileage', label: 'Mileage', unit: 'km', color: 'stroke-emerald-500' },
];

function Sparkline({ values, label, unit, color }: { values: number[]; label: string; unit: string; color: string }) {
  const finite = values.filter((v) => Number.isFinite(v));
  if (finite.length < 2) {
    return (
      <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
        <p className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</p>
        <p className="mt-2 text-sm text-slate-400">Need more data</p>
      </div>
    );
  }
  const min = Math.min(...finite);
  const max = Math.max(...finite);
  const range = max - min === 0 ? 1 : max - min;
  const width = 120;
  const height = 32;
  const pad = 2;
  const plotW = width - pad * 2;
  const plotH = height - pad * 2;
  const points = finite.map((v, i) => {
    const x = pad + (i / (finite.length - 1)) * plotW;
    const y = pad + (1 - (v - min) / range) * plotH;
    return `${x},${y}`;
  });

  return (
    <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</p>
        <p className="text-xs font-semibold">{formatNumber(finite[finite.length - 1])} {unit}</p>
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} className="mt-2 h-8 w-full" role="img" aria-label={`${label} trend`}>
        <polyline points={points.join(' ')} fill="none" className={color} strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round" />
      </svg>
    </div>
  );
}

export function TelemetrySparklines({ readings, metrics = DEFAULT_METRICS }: TelemetrySparklinesProps) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
      {metrics.map((m) => (
        <Sparkline
          key={m.key}
          values={readings.map((r) => {
            const v = (r as unknown as Record<string, unknown>)[m.key];
            return typeof v === 'number' ? v : NaN;
          })}
          label={m.label}
          unit={m.unit}
          color={m.color}
        />
      ))}
    </div>
  );
}