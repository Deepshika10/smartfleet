import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { ComponentPredictionResult } from '../types/componentPredictions';

const mocks = vi.hoisted(() => ({
  useComponentPrediction: vi.fn(),
}));

vi.mock('../hooks/useComponentPredictions', () => ({
  useComponentPrediction: mocks.useComponentPrediction,
}));

import { ComponentPredictionPanel } from '../components/predictions/ComponentPredictionPanel';

const BASE_RESULT: ComponentPredictionResult = {
  vehicle_id: 1,
  component_id: 11,
  component_type: 'Tire',
  status: 'ok',
  prediction_available: true,
  prediction_value: 1170,
  unit: 'km',
  interval: { level: 0.95, lower: 1050, upper: 1290, method: 'moving_block_residual_bootstrap_rul', valid_samples: 300 },
  data_sufficiency: { accepted_count: 12 },
  quality_flags: [],
  reasons: [],
  model: { name: 'tire_theil_sen_projection', version: 'tire-prediction-v2' },
  explanation: { summary: 'RUL km estimated from robust tread wear rate.' },
  abnormal_flags: [],
  details: {},
  assumptions: ['Safe tread threshold is a prototype assumption.'],
  data_provenance: 'persisted_vehicle_telemetry',
  uses_generated_training_data: false,
  synthetic_data_caveat: 'Synthetic CSV datasets are for testing only.',
};

function mockMutation(overrides: Record<string, unknown> = {}) {
  const mutateAsync = vi.fn();
  mocks.useComponentPrediction.mockReturnValue({
    mutateAsync,
    reset: vi.fn(),
    isPending: false,
    isError: false,
    error: null,
    ...overrides,
  });
  return mutateAsync;
}

describe('ComponentPredictionPanel', () => {
  beforeEach(() => {
    mocks.useComponentPrediction.mockReset();
  });

  it('runs prediction and shows value, unit, interval and explanation', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue(BASE_RESULT);
    render(<ComponentPredictionPanel vehicleId={1} componentId={11} componentType="Tire" />);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() => expect(screen.getByText(/1,170 km/)).toBeInTheDocument());
    expect(screen.getByText('Status:')).toBeInTheDocument();
    expect(screen.getByText('ok')).toBeInTheDocument();
    expect(screen.getByText(/bootstrap interval:/)).toBeInTheDocument();
    expect(screen.getByText(/tire_theil_sen_projection/)).toBeInTheDocument();
    expect(screen.getByText(/robust tread wear rate/)).toBeInTheDocument();
    expect(mutateAsync).toHaveBeenCalledWith({ vehicleId: 1, componentId: 11 });
  });

  it('shows insufficient-data state with reasons and no fabricated value', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      status: 'insufficient_data',
      prediction_available: false,
      prediction_value: null,
      unit: 'km',
      interval: null,
      reasons: ['insufficient_readings'],
      quality_flags: ['insufficient_readings'],
    });
    render(<ComponentPredictionPanel vehicleId={1} componentId={11} componentType="Tire" />);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() =>
      expect(screen.getByRole('heading', { name: 'Insufficient data' })).toBeInTheDocument(),
    );
    expect(screen.getAllByText('insufficient_readings').length).toBeGreaterThan(0);
    expect(screen.queryByText(/Predicted remaining useful life/)).not.toBeInTheDocument();
  });

  it('labels battery health indicator as resistance-based, not capacity SOH', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      component_type: 'Battery',
      unit: 'charge_cycles',
      prediction_value: 12,
      details: {
        resistance_health_indicator_pct: 55.6,
        health_indicator: {
          value: 55.6,
          unit: '%',
          note: 'Not capacity-based State of Health; capacity measurements are unavailable.',
        },
      },
    });
    render(<ComponentPredictionPanel vehicleId={1} componentId={14} componentType="Battery" />);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() => expect(screen.getByText(/Resistance health indicator:/)).toBeInTheDocument());
    expect(screen.getByText(/Not capacity-based State of Health/)).toBeInTheDocument();
  });

  it('shows battery resistance health context when RUL is insufficient', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      component_type: 'Battery',
      status: 'insufficient_data',
      prediction_available: false,
      prediction_value: null,
      unit: 'charge_cycles',
      interval: null,
      reasons: ['insufficient_resistance_growth_trend'],
      quality_flags: ['insufficient_resistance_growth_trend'],
      details: {
        resistance_health_indicator_pct: 55.6,
        health_indicator: {
          value: 55.6,
          unit: '%',
          note: 'Not capacity-based State of Health; capacity measurements are unavailable.',
        },
      },
    });
    render(<ComponentPredictionPanel vehicleId={1} componentId={14} componentType="Battery" />);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() =>
      expect(screen.getByRole('heading', { name: 'Insufficient data' })).toBeInTheDocument(),
    );
    expect(screen.getByText(/Resistance health indicator:/)).toBeInTheDocument();
    expect(screen.getByText(/55.6%/)).toBeInTheDocument();
    expect(screen.getByText(/NOT capacity-based State of Health/)).toBeInTheDocument();
    expect(screen.queryByText(/Predicted remaining useful life/)).not.toBeInTheDocument();
  });

  it('does not fabricate a battery resistance health indicator when absent or null', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      component_type: 'Battery',
      unit: 'charge_cycles',
      prediction_value: 12,
      details: { resistance_health_indicator_pct: null },
    });
    render(<ComponentPredictionPanel vehicleId={1} componentId={14} componentType="Battery" />);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() => expect(screen.getByText(/12 charge_cycles/)).toBeInTheDocument());
    expect(screen.queryByText(/Resistance health indicator/)).not.toBeInTheDocument();
  });

  it('clears a previous result when a new request fails and shows the error', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValueOnce(BASE_RESULT).mockRejectedValueOnce(new Error('API unavailable'));
    render(<ComponentPredictionPanel vehicleId={1} componentId={11} componentType="Tire" />);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() => expect(screen.getByText(/1,170 km/)).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('API unavailable'));
    expect(screen.queryByText(/1,170 km/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Predicted remaining useful life/)).not.toBeInTheDocument();
    expect(screen.queryByText('No prediction yet')).not.toBeInTheDocument();
  });

  it('clears previous results when the selected component changes', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue(BASE_RESULT);
    const { rerender } = render(
      <ComponentPredictionPanel vehicleId={1} componentId={11} componentType="Tire" />,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() => expect(screen.getByText(/1,170 km/)).toBeInTheDocument());

    rerender(<ComponentPredictionPanel vehicleId={1} componentId={13} componentType="Engine Oil" />);
    await waitFor(() => expect(screen.queryByText(/1,170 km/)).not.toBeInTheDocument());
    expect(screen.getByText('No prediction yet')).toBeInTheDocument();
  });

  it('shows an unavailable-interval message when interval is null', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({ ...BASE_RESULT, interval: null });
    render(<ComponentPredictionPanel vehicleId={1} componentId={11} componentType="Tire" />);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() => expect(screen.getByText(/1,170 km/)).toBeInTheDocument());
    expect(screen.getByText(/No uncertainty interval is available/)).toBeInTheDocument();
    expect(screen.queryByText(/bootstrap interval/i)).not.toBeInTheDocument();
  });

  it('explains a threshold-reached result instead of showing a zero-width bootstrap interval', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      prediction_value: 0,
      interval: {
        level: 0.95,
        lower: 0,
        upper: 0,
        method: 'threshold_reached_no_interval_needed',
      },
    });
    render(<ComponentPredictionPanel vehicleId={1} componentId={11} componentType="Tire" />);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() =>
      expect(screen.getByText(/configured tread threshold has already been reached/)).toBeInTheDocument(),
    );
    expect(screen.queryByText(/bootstrap interval/i)).not.toBeInTheDocument();
  });

  it('shows abnormal condition flags separately', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      component_type: 'Engine Oil',
      unit: 'engine_hours',
      prediction_value: 24,
      abnormal_flags: [
        { code: 'temperature_high', severity: 'medium', metric: 'oil_temperature_c', value: 130, threshold: 120, message: 'Oil temperature above prototype alert threshold.' },
      ],
    });
    render(<ComponentPredictionPanel vehicleId={1} componentId={13} componentType="Engine Oil" />);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() => expect(screen.getByText('Abnormal condition flags')).toBeInTheDocument());
    expect(screen.getByText('temperature_high')).toBeInTheDocument();
  });
});
