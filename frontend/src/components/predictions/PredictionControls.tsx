import { Button } from '../ui/Button';
import { Loading } from '../ui/Loading';

interface PredictionControlsProps {
  disabled: boolean;
  isLstmPending: boolean;
  isFailurePending: boolean;
  isShapPending: boolean;
  isFullPending: boolean;
  fullStep: string | null;
  onRunLstm: () => void;
  onRunFailure: () => void;
  onRunShap: () => void;
  onRunFull: () => void;
}

export function PredictionControls({
  disabled,
  isLstmPending,
  isFailurePending,
  isShapPending,
  isFullPending,
  fullStep,
  onRunLstm,
  onRunFailure,
  onRunShap,
  onRunFull,
}: PredictionControlsProps) {
  const busy = isLstmPending || isFailurePending || isShapPending || isFullPending;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button onClick={onRunLstm} disabled={disabled || busy}>
        {isLstmPending ? <Loading label="Running LSTM…" /> : 'Run LSTM RUL Prediction'}
      </Button>
      <Button variant="secondary" onClick={onRunFailure} disabled={disabled || busy}>
        {isFailurePending ? <Loading label="Calculating…" /> : 'Calculate Failure Probability'}
      </Button>
      <Button variant="secondary" onClick={onRunShap} disabled={disabled || busy}>
        {isShapPending ? <Loading label="Generating SHAP…" /> : 'Generate SHAP Explanation'}
      </Button>
      <Button variant="secondary" onClick={onRunFull} disabled={disabled || busy}>
        {isFullPending ? <Loading label={fullStep ?? 'Running…'} /> : 'Run Full Analysis'}
      </Button>
    </div>
  );
}