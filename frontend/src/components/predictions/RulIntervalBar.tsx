import { formatNumber } from '../../utils/formatters';

interface RulIntervalBarProps {
  predicted: number | null;
  lower: number | null;
  upper: number | null;
}

export function RulIntervalBar({ predicted, lower, upper }: RulIntervalBarProps) {
  const valid =
    predicted !== null && lower !== null && upper !== null &&
    Number.isFinite(predicted) && Number.isFinite(lower) && Number.isFinite(upper) &&
    upper >= lower && predicted >= 0 && lower >= 0;

  if (!valid) {
    return (
      <div className="rounded-lg border border-dashed border-slate-300 p-4 text-sm text-slate-500 dark:border-slate-700 dark:text-slate-400">
        No valid RUL interval available.
      </div>
    );
  }

  const safeLower = lower as number;
  const safeUpper = upper as number;
  const safePredicted = predicted as number;
  const max = Math.max(safeUpper, safePredicted, 1) * 1.1;
  const lowerPct = (safeLower / max) * 100;
  const upperPct = (safeUpper / max) * 100;
  const predPct = (safePredicted / max) * 100;

  return (
    <div className="space-y-3">
      <div className="relative h-6 rounded-full bg-slate-100 dark:bg-slate-800">
        <div
          className="absolute top-0 h-6 rounded-full bg-blue-200 dark:bg-blue-900/40"
          style={{ left: `${lowerPct}%`, width: `${Math.max(upperPct - lowerPct, 0.5)}%` }}
        />
        <div
          className="absolute top-1/2 h-3 w-3 -translate-y-1/2 rounded-full bg-blue-600 ring-2 ring-white dark:ring-slate-900"
          style={{ left: `calc(${predPct}% - 6px)` }}
        />
      </div>
      <div className="flex justify-between text-xs text-slate-500 dark:text-slate-400">
        <span>Lower: {formatNumber(safeLower)} d</span>
        <span>Predicted: {formatNumber(safePredicted)} d</span>
        <span>Upper: {formatNumber(safeUpper)} d</span>
      </div>
      <p className="text-xs text-slate-500 dark:text-slate-400">
        Interval is an approximate Monte Carlo Dropout uncertainty estimate (±1.96σ), not a guarantee.
      </p>
    </div>
  );
}