import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { useComponents } from '../hooks/useComponents';
import { useVehicles } from '../hooks/useVehicles';
import {
  useExplainLstm,
  useFailureProbability,
  usePersistedFailureProbability,
  usePersistedRulUncertainty,
  usePredictLstm,
} from '../hooks/usePredictions';
import type { FailureProbabilityResult, LstmPredictionResult, ShapExplanationResult } from '../types/predictions';
import { ComponentList } from '../components/domain/ComponentList';
import { VehicleList } from '../components/domain/VehicleList';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { Loading } from '../components/ui/Loading';
import { PageHeader } from '../components/ui/PageHeader';
import { PredictionControls } from '../components/predictions/PredictionControls';
import { ComponentPredictionPanel } from '../components/predictions/ComponentPredictionPanel';
import { PredictionOverviewCards } from '../components/predictions/PredictionOverviewCards';
import { PredictionStatusBanner } from '../components/predictions/PredictionStatusBanner';
import { RulIntervalBar } from '../components/predictions/RulIntervalBar';
import { FailureProbabilityGauge } from '../components/predictions/FailureProbabilityGauge';
import { ShapChart } from '../components/predictions/ShapChart';

export default function PredictionsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const vehicles = useVehicles();
  const components = useComponents();

  const selectedVehicleId = Number(searchParams.get('vehicle')) || null;
  const selectedComponentId = Number(searchParams.get('component')) || null;

  const vehicleList = vehicles.data ?? [];

  const effectiveVehicleId =
    selectedVehicleId && vehicleList.some((v) => v.id === selectedVehicleId)
      ? selectedVehicleId
      : vehicleList[0]?.id ?? null;

  const componentList = (components.data ?? []).filter(
    (c) => c.vehicle_id === effectiveVehicleId
  );

  const effectiveComponentId =
    selectedComponentId && componentList.some((c) => c.id === selectedComponentId)
      ? selectedComponentId
      : componentList[0]?.id ?? null;

  const selectedComponent = componentList.find((c) => c.id === effectiveComponentId) ?? null;
  const selectedComponentType = selectedComponent?.component_type ?? null;
  const isBrakePad = selectedComponentType === 'Brake Pad';
  const isGenericComponent =
    selectedComponentType === 'Tire' ||
    selectedComponentType === 'Engine Oil' ||
    selectedComponentType === 'Battery';

  // prediction state, isolated per selection
  const [lstmResult, setLstmResult] = useState<LstmPredictionResult | null>(null);
  const [failureResult, setFailureResult] = useState<FailureProbabilityResult | null>(null);
  const [shapResult, setShapResult] = useState<ShapExplanationResult | null>(null);
  const [fullStep, setFullStep] = useState<string | null>(null);
  const [pipelineError, setPipelineError] = useState<string | null>(null);
  const [pipelineSuccess, setPipelineSuccess] = useState(false);
  const [lstmRan, setLstmRan] = useState(false);

  const predictLstm = usePredictLstm();
  const failureProb = useFailureProbability();
  const explainShap = useExplainLstm();
  // Persisted Brake Pad hooks are disabled for other component types.
  const persistedUncertainty = usePersistedRulUncertainty(
    effectiveVehicleId,
    effectiveComponentId,
    isBrakePad
  );
  const persistedFailure = usePersistedFailureProbability(
    effectiveVehicleId,
    effectiveComponentId,
    isBrakePad
  );

  // Clear results when selection changes
  useEffect(() => {
    setLstmResult(null);
    setFailureResult(null);
    setShapResult(null);
    setFullStep(null);
    setPipelineError(null);
    setPipelineSuccess(false);
    setLstmRan(false);
    predictLstm.reset();
    failureProb.reset();
    explainShap.reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [effectiveVehicleId, effectiveComponentId]);

  const handleSelectVehicle = (id: number) => {
    const params = new URLSearchParams(searchParams);
    params.set('vehicle', String(id));
    params.delete('component');
    setSearchParams(params, { replace: true });
  };

  const handleSelectComponent = (id: number) => {
    const params = new URLSearchParams(searchParams);
    if (effectiveVehicleId !== null) params.set('vehicle', String(effectiveVehicleId));
    params.set('component', String(id));
    setSearchParams(params, { replace: true });
  };

  // Load persisted results without running inference.
  useEffect(() => {
    if (lstmResult) return;
    const rows = persistedUncertainty.data;
    if (rows && rows.length > 0) {
      const r = rows[0];
      setLstmResult({
        prediction_id: r.id,
        vehicle_id: r.vehicle_id,
        component_id: r.component_id,
        model: r.model_name,
        uncertainty_method: r.uncertainty_method,
        predicted_rul_days: r.predicted_rul,
        uncertainty_days: r.uncertainty,
        lower_bound_days: r.lower_bound,
        upper_bound_days: r.upper_bound,
        mc_samples: 0,
      });
    }
  }, [persistedUncertainty.data, effectiveVehicleId, effectiveComponentId, lstmResult]);

  useEffect(() => {
    if (failureResult || lstmRan) return;
    const rows = persistedFailure.data;
    if (rows && rows.length > 0) {
      const r = rows[0];
      setFailureResult({
        vehicle_id: r.vehicle_id,
        component_id: r.component_id,
        predicted_rul: r.predicted_rul,
        uncertainty: r.uncertainty,
        failure_probability: r.failure_probability,
        risk_level: r.risk_level,
      });
    }
  }, [persistedFailure.data, effectiveVehicleId, effectiveComponentId, failureResult, lstmRan]);

  const runLstm = async () => {
    if (effectiveVehicleId === null || effectiveComponentId === null) return;
    setPipelineError(null);
    setPipelineSuccess(false);
    try {
      const res = await predictLstm.mutateAsync({
        vehicleId: effectiveVehicleId,
        componentId: effectiveComponentId,
      });
      setLstmResult(res);
      setLstmRan(true);
      setFailureResult(null);
    } catch (e) {
      setPipelineError(e instanceof Error ? e.message : 'LSTM prediction failed');
    }
  };

  const runFailure = async () => {
    if (effectiveVehicleId === null || effectiveComponentId === null) return;
    setPipelineError(null);
    setPipelineSuccess(false);
    try {
      const res = await failureProb.mutateAsync({
        vehicleId: effectiveVehicleId,
        componentId: effectiveComponentId,
      });
      setFailureResult(res);
    } catch (e) {
      setPipelineError(e instanceof Error ? e.message : 'Failure probability calculation failed');
    }
  };

  const runShap = async () => {
    if (effectiveVehicleId === null || effectiveComponentId === null) return;
    setPipelineError(null);
    setPipelineSuccess(false);
    try {
      const res = await explainShap.mutateAsync({
        vehicleId: effectiveVehicleId,
        componentId: effectiveComponentId,
      });
      setShapResult(res);
    } catch (e) {
      setPipelineError(e instanceof Error ? e.message : 'SHAP explanation failed');
    }
  };

  const runFull = async () => {
    if (effectiveVehicleId === null || effectiveComponentId === null) return;
    setPipelineError(null);
    setPipelineSuccess(false);
    setFullStep('Step 1/3 — Running LSTM prediction');
    try {
      const lstm = await predictLstm.mutateAsync({
        vehicleId: effectiveVehicleId,
        componentId: effectiveComponentId,
      });
      setLstmResult(lstm);
      setLstmRan(true);
      setFailureResult(null);
      setFullStep('Step 2/3 — Calculating failure probability');
      const failure = await failureProb.mutateAsync({
        vehicleId: effectiveVehicleId,
        componentId: effectiveComponentId,
      });
      setFailureResult(failure);
      setFullStep('Step 3/3 — Generating SHAP explanation');
      const shap = await explainShap.mutateAsync({
        vehicleId: effectiveVehicleId,
        componentId: effectiveComponentId,
      });
      setShapResult(shap);
      setPipelineSuccess(true);
    } catch (e) {
      setPipelineError(e instanceof Error ? e.message : 'Predictive analysis failed');
    } finally {
      setFullStep(null);
    }
  };

  const isLoading = vehicles.isLoading || components.isLoading;

  if (isLoading) {
    return (
      <div>
        <PageHeader title="Predictions" description="AI-based predictive analytics." />
        <Loading label="Loading fleet…" />
      </div>
    );
  }

  if (vehicles.isError || components.isError) {
    return (
      <div>
        <PageHeader title="Predictions" description="AI-based predictive analytics." />
        <EmptyState title="Failed to load" description="Could not retrieve vehicles or components." />
      </div>
    );
  }

  const hasSelection = effectiveVehicleId !== null && effectiveComponentId !== null;
  const predictionsSupported = selectedComponentType === null || isBrakePad || isGenericComponent;

  return (
    <div>
      <PageHeader
        title="Predictions"
        description="Run component-specific predictive analytics for Brake Pad, Tire, Engine Oil, or Battery."
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-3">
          <Card title="Vehicles">
            <VehicleList vehicles={vehicleList} selectedId={effectiveVehicleId} onSelect={handleSelectVehicle} />
          </Card>
        </div>

        <div className="lg:col-span-3">
          <Card title="Components">
            {effectiveVehicleId === null ? (
              <EmptyState title="No vehicle selected" description="Select a vehicle to view its components." />
            ) : componentList.length === 0 ? (
              <EmptyState title="No components" description="This vehicle has no registered components." />
            ) : (
              <ComponentList components={componentList} selectedId={effectiveComponentId} onSelect={handleSelectComponent} />
            )}
          </Card>
        </div>

        <div className="lg:col-span-6 space-y-6">
          {!hasSelection ? (
            <EmptyState title="Select a component" description="Choose a vehicle and component to run predictive analysis." />
          ) : !predictionsSupported ? (
            <Card title="Predictions not available">
              <EmptyState
                title="No predictive models for this component"
                description={`Predictive analytics are available for Brake Pad, Tire, Engine Oil, and Battery components. Selected component type: ${selectedComponentType}. Manual telemetry and simulator ticks remain fully supported on the Simulator page.`}
              />
            </Card>
          ) : !isBrakePad && isGenericComponent ? (
            <ComponentPredictionPanel
              key={`${effectiveVehicleId}-${effectiveComponentId}`}
              vehicleId={effectiveVehicleId as number}
              componentId={effectiveComponentId as number}
              componentType={selectedComponentType as string}
            />
          ) : (
            <>
              <Card title="Prediction controls">
                <PredictionControls
                  disabled={false}
                  isLstmPending={predictLstm.isPending}
                  isFailurePending={failureProb.isPending}
                  isShapPending={explainShap.isPending}
                  isFullPending={fullStep !== null}
                  fullStep={fullStep}
                  onRunLstm={runLstm}
                  onRunFailure={runFailure}
                  onRunShap={runShap}
                  onRunFull={runFull}
                />
                <PredictionStatusBanner step={fullStep} error={pipelineError} success={pipelineSuccess} />
                <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
                  Predictions are not run automatically. Each action calls the backend and may take several seconds (LSTM uses 100 Monte Carlo samples).
                </p>
              </Card>

              {!lstmResult && !failureResult && !shapResult ? (
                <EmptyState title="No prediction yet" description="Run LSTM RUL Prediction to see results." />
              ) : (
                <>
                  <PredictionOverviewCards lstm={lstmResult} failure={failureResult} />

                  {lstmResult && (
                    <Card title="RUL prediction interval" description="Point estimate with Monte Carlo Dropout uncertainty.">
                      <RulIntervalBar
                        predicted={lstmResult.predicted_rul_days}
                        lower={lstmResult.lower_bound_days}
                        upper={lstmResult.upper_bound_days}
                      />
                      {lstmResult.predicted_rul_days === 0 && (
                        <p className="mt-2 text-sm text-red-600 dark:text-red-400">Component predicted at end of life.</p>
                      )}
                    </Card>
                  )}

                  {failureResult && (
                    <Card title="Failure probability" description="Probability that RUL falls within the 30-day horizon.">
                      <FailureProbabilityGauge
                        probability={failureResult.failure_probability}
                        riskLevel={failureResult.risk_level}
                      />
                    </Card>
                  )}

                  {shapResult && (
                    <Card title="SHAP explainability" description="Relative feature contributions to the model output.">
                      <ShapChart explanation={shapResult.explanation} mostInfluential={shapResult.most_influential_feature} />
                      <div className="mt-3 text-xs text-slate-500 dark:text-slate-400">
                        SHAP model prediction: {shapResult.predicted_rul_days.toFixed(2)} days (may differ slightly from the LSTM prediction above).
                      </div>
                    </Card>
                  )}
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}