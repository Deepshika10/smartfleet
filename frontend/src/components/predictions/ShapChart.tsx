import { cn } from '../../utils/cn';

interface ShapChartProps {
  explanation: Record<string, number> | null;
  mostInfluential: string | null;
}

const FEATURE_LABELS: Record<string, string> = {
  temperature: 'Temperature',
  thickness: 'Thickness',
  braking_frequency: 'Braking frequency',
  mileage: 'Mileage',
};

export function ShapChart({ explanation, mostInfluential }: ShapChartProps) {
  if (!explanation) {
    return <p className="text-sm text-slate-500 dark:text-slate-400">No SHAP explanation available.</p>;
  }

  const entries = Object.entries(explanation)
    .filter(([, v]) => Number.isFinite(v))
    .map(([k, v]) => ({ key: k, label: FEATURE_LABELS[k] ?? k, value: v, abs: Math.abs(v) }))
    .sort((a, b) => b.abs - a.abs);

  const maxAbs = Math.max(...entries.map((e) => e.abs), 1);

  return (
    <div className="space-y-3">
      {entries.map((e) => {
        const width = (e.abs / maxAbs) * 100;
        const positive = e.value >= 0;
        const influential = e.key === mostInfluential;
        return (
          <div key={e.key} className="space-y-1">
            <div className="flex items-center justify-between text-sm">
              <span className={cn('font-medium', influential && 'text-blue-600 dark:text-blue-400')}>
                {e.label} {influential && '(most influential)'}
              </span>
              <span className={cn('tabular-nums', positive ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400')}>
                {e.value >= 0 ? '+' : ''}{e.value.toFixed(4)}
              </span>
            </div>
            <div className="h-2 w-full rounded-full bg-slate-100 dark:bg-slate-800">
              <div
                className={cn('h-2 rounded-full', positive ? 'bg-emerald-500' : 'bg-red-500')}
                style={{ width: `${width}%` }}
              />
            </div>
          </div>
        );
      })}
      <p className="text-xs text-slate-500 dark:text-slate-400">
        Relative model contribution — shows how features influence the model's predicted output. These are model explanations, not causal relationships.
      </p>
    </div>
  );
}