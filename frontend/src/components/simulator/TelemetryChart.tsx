import { formatNumber } from '../../utils/formatters';
import type { SensorReading } from '../../api/sensorReadings';

interface TelemetryChartProps {
  readings: SensorReading[];
  /** Record key plotted on the Y axis (e.g. "thickness", "oil_viscosity_cst"). */
  valueKey: string;
  label: string;
  unit: string;
}

export function TelemetryChart({ readings, valueKey, label, unit }: TelemetryChartProps) {
  const values = readings
    .map((r) => (r as unknown as Record<string, unknown>)[valueKey])
    .filter((v): v is number => typeof v === 'number' && Number.isFinite(v));
  if (values.length < 2) {
    return <p className="text-sm text-slate-500 dark:text-slate-400">Need at least 2 readings to show degradation.</p>;
  }

  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min === 0 ? 1 : max - min;
  const width = 320;
  const height = 140;
  const padX = 12;
  const padY = 12;
  const plotWidth = width - padX * 2;
  const plotHeight = height - padY * 2;

  const points = values.map((v, i) => {
    const x = padX + (i / (values.length - 1)) * plotWidth;
    const y = padY + (1 - (v - min) / range) * plotHeight;
    return `${x},${y}`;
  });

  const last = values[values.length - 1];

  return (
    <div className="space-y-2">
      <svg viewBox={`0 0 ${width} ${height}`} className="h-40 w-full" role="img" aria-label={label}>
        <line x1={padX} y1={height - padY} x2={width - padX} y2={height - padY} className="stroke-slate-200 dark:stroke-slate-700" strokeWidth={1} />
        <line x1={padX} y1={padY} x2={padX} y2={height - padY} className="stroke-slate-200 dark:stroke-slate-700" strokeWidth={1} />
        <polyline points={points.join(' ')} fill="none" className="stroke-blue-500" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
        {points.length > 0 && (
          <circle
            cx={parseFloat(points[points.length - 1].split(',')[0])}
            cy={parseFloat(points[points.length - 1].split(',')[1])}
            r="3"
            className="fill-blue-600"
          />
        )}
      </svg>
      <div className="flex justify-between text-xs text-slate-500 dark:text-slate-400">
        <span>Min: {formatNumber(min)} {unit}</span>
        <span>Latest: {formatNumber(last)} {unit}</span>
        <span>Max: {formatNumber(max)} {unit}</span>
      </div>
    </div>
  );
}
