import type { LstmPredictionResult, FailureProbabilityResult } from '../../types/predictions';
import { formatNumber } from '../../utils/formatters';
import { Card } from '../ui/Card';
import { StatusBadge } from '../ui/StatusBadge';

interface PredictionOverviewCardsProps {
  lstm: LstmPredictionResult | null;
  failure: FailureProbabilityResult | null;
}

const riskTone = (level: string) => {
  switch (level) {
    case 'CRITICAL':
      return 'danger' as const;
    case 'HIGH':
      return 'warning' as const;
    case 'MEDIUM':
      return 'info' as const;
    case 'LOW':
      return 'success' as const;
    default:
      return 'neutral' as const;
  }
};

export function PredictionOverviewCards({ lstm, failure }: PredictionOverviewCardsProps) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <Card title="Predicted RUL">
        <p className="text-3xl font-semibold tracking-tight">
          {lstm ? `${formatNumber(lstm.predicted_rul_days)} days` : '—'}
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          {lstm ? `${lstm.model} · ${lstm.mc_samples ? `MC Dropout (${lstm.mc_samples} samples)` : 'Persisted result'}` : 'Run LSTM prediction'}
        </p>
        {lstm && <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Prediction ID: {lstm.prediction_id}</p>}
      </Card>

      <Card title="Uncertainty">
        <p className="text-3xl font-semibold tracking-tight">
          {lstm ? `±${formatNumber(lstm.uncertainty_days)} days` : '—'}
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          {lstm
            ? `Interval: ${formatNumber(lstm.lower_bound_days)} – ${formatNumber(lstm.upper_bound_days)} days`
            : 'No prediction yet'}
        </p>
      </Card>

      <Card title="Failure probability">
        <p className="text-3xl font-semibold tracking-tight">
          {failure ? `${formatNumber(failure.failure_probability * 100, 2)}%` : '—'}
        </p>
        <div className="mt-1 flex items-center gap-2">
          {failure && <StatusBadge label={failure.risk_level} tone={riskTone(failure.risk_level)} />}
          <span className="text-xs text-slate-500 dark:text-slate-400">
            {failure ? 'P(RUL < 30 days)' : 'Run failure probability'}
          </span>
        </div>
      </Card>

      <Card title="Model RUL (failure prob.)">
        <p className="text-3xl font-semibold tracking-tight">
          {failure ? `${formatNumber(failure.predicted_rul)} days` : '—'}
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          {failure ? `Uncertainty ${formatNumber(failure.uncertainty)} days` : 'Derived from latest uncertainty record'}
        </p>
      </Card>
    </div>
  );
}