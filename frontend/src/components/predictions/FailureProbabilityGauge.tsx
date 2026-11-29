import { cn } from '../../utils/cn';
import { formatNumber } from '../../utils/formatters';
interface FailureProbabilityGaugeProps {
  probability: number | null;
  riskLevel: string | null;
}

const riskColor = (level: string | null) => {
  switch (level) {
    case 'CRITICAL':
      return 'bg-red-500';
    case 'HIGH':
      return 'bg-orange-500';
    case 'MEDIUM':
      return 'bg-amber-500';
    case 'LOW':
      return 'bg-emerald-500';
    default:
      return 'bg-slate-400';
  }
};

export function FailureProbabilityGauge({ probability, riskLevel }: FailureProbabilityGaugeProps) {
  const valid = probability !== null && Number.isFinite(probability) && probability >= 0 && probability <= 1;
  const pct = valid ? (probability as number) * 100 : 0;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between text-sm">
        <span className="text-slate-500 dark:text-slate-400">Failure probability</span>
        <span className="font-semibold">{valid ? `${formatNumber(probability! * 100, 2)}%` : '—'}</span>
      </div>
      <div className="h-3 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
        <div className={cn('h-3 rounded-full transition-all', riskColor(riskLevel))} style={{ width: `${pct}%` }} />
      </div>
      <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
        <span>Risk: {riskLevel ?? '—'}</span>
        <span>Thresholds: LOW &lt;0.4 · MEDIUM 0.4–0.7 · HIGH 0.7–0.9 · CRITICAL ≥0.9</span>
      </div>
    </div>
  );
}