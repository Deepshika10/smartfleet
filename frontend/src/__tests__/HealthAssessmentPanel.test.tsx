import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { HealthAssessmentResult } from '../types/healthAssessment';

const mocks = vi.hoisted(() => ({
  useRunHealthAssessment: vi.fn(),
}));

vi.mock('../hooks/useHealthAssessment', () => ({
  useRunHealthAssessment: mocks.useRunHealthAssessment,
}));

import { HealthAssessmentPanel } from '../components/health/HealthAssessmentPanel';

const BASE_RESULT: HealthAssessmentResult = {
  vehicle_id: 1,
  component_id: 11,
  component_type: 'Tire',
  health_status: 'WARNING',
  urgency: 'Inspect soon.',
  confidence: 'MEDIUM',
  predicted_rul: 1170,
  predicted_rul_unit: 'km',
  uncertainty: 120,
  uncertainty_source: 'interval_half_width',
  rul_interval: { lower: 1050, upper: 1290 },
  health: { health_status: 'WARNING', health_score: 55, confidence: 'MEDIUM' },
  degradation: { available: true, value: 0.012, metric: 'tread_depth_mm', unit: 'mm/1000km' },
  health_indicators: [{ name: 'tread_margin_mm', value: 3.25, unit: 'mm' }],
  abnormal_flags: [],
  quality_flags: [],
  data_gaps: [],
  summary: 'Tire health_status=WARNING; predicted_rul=1170.00 km.',
};

function mockMutation(overrides: Record<string, unknown> = {}) {
  const mutateAsync = vi.fn();
  mocks.useRunHealthAssessment.mockReturnValue({
    mutateAsync,
    reset: vi.fn(),
    isPending: false,
    isError: false,
    error: null,
    ...overrides,
  });
  return mutateAsync;
}

function renderPanel(componentType = 'Tire', componentId = 11) {
  return render(
    <HealthAssessmentPanel vehicleId={1} componentId={componentId} componentType={componentType} />,
  );
}

describe('HealthAssessmentPanel', () => {
  beforeEach(() => {
    mocks.useRunHealthAssessment.mockReset();
  });

  it('shows Tire RUL in km with uncertainty and native degradation units', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue(BASE_RESULT);
    renderPanel('Tire');

    fireEvent.click(screen.getByRole('button', { name: 'Run health assessment' }));
    await waitFor(() => expect(screen.getByText(/1,170 km/)).toBeInTheDocument());

    expect(screen.getByText(/1,050 – 1,290 km/)).toBeInTheDocument();
    expect(screen.getByText('MEDIUM')).toBeInTheDocument();
    expect(screen.getByText(/mm\/1000km/)).toBeInTheDocument();
    expect(screen.getByText('Tread Margin (mm)')).toBeInTheDocument();
    expect(mutateAsync).toHaveBeenCalledWith({ vehicleId: 1, componentId: 11 });
  });

  it('shows Engine Oil RUL in engine hours and Battery RUL in charge cycles', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      component_type: 'Engine Oil',
      predicted_rul: 24,
      predicted_rul_unit: 'engine_hours',
      rul_interval: null,
    });
    const { unmount } = renderPanel('Engine Oil', 12);
    fireEvent.click(screen.getByRole('button', { name: 'Run health assessment' }));
    await waitFor(() => expect(screen.getByText(/24 engine hours/)).toBeInTheDocument());
    unmount();

    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      component_type: 'Battery',
      predicted_rul: 12,
      predicted_rul_unit: 'charge_cycles',
      rul_interval: null,
    });
    renderPanel('Battery', 13);
    fireEvent.click(screen.getByRole('button', { name: 'Run health assessment' }));
    await waitFor(() => expect(screen.getByText(/12 charge cycles/)).toBeInTheDocument());
  });

  it('does not show uncertainty when the interval is missing', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({ ...BASE_RESULT, rul_interval: null });
    renderPanel('Tire');

    fireEvent.click(screen.getByRole('button', { name: 'Run health assessment' }));
    await waitFor(() => expect(screen.getByText(/1,170 km/)).toBeInTheDocument());

    expect(screen.getByText('Uncertainty')).toBeInTheDocument();
    expect(screen.getAllByText('Not available').length).toBeGreaterThan(0);
    expect(screen.queryByText(/–/)).not.toBeInTheDocument();
  });

  it('shows insufficient telemetry without fabricating a score or zero RUL', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      health_status: 'INSUFFICIENT_DATA',
      confidence: null,
      predicted_rul: null,
      predicted_rul_unit: 'km',
      uncertainty: null,
      rul_interval: null,
      health: { health_status: 'INSUFFICIENT_DATA', health_score: null, confidence: null },
      degradation: { available: false, value: null, metric: null, unit: null, reason: 'insufficient_readings' },
      health_indicators: [],
      data_gaps: ['insufficient_readings'],
    });
    renderPanel('Tire');

    fireEvent.click(screen.getByRole('button', { name: 'Run health assessment' }));
    await waitFor(() => expect(screen.getByText('Insufficient telemetry for a reliable score')).toBeInTheDocument());

    expect(screen.getByText('Prediction unavailable')).toBeInTheDocument();
    expect(screen.queryByText(/^0 km$/)).not.toBeInTheDocument();
    expect(screen.getByText(/Data gaps: insufficient_readings/)).toBeInTheDocument();
  });

  it('keeps Brake Pad backward compatibility with predicted_rul_days', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      vehicle_id: 1,
      component_id: 21,
      health_status: 'HEALTHY',
      urgency: 'Continue monitoring.',
      confidence: 'HIGH',
      predicted_rul_days: 90,
      uncertainty_days: 5,
      failure_probability: 0.1,
      risk_level: 'LOW',
      summary: 'Brake pad healthy.',
    });
    renderPanel('Brake Pad', 21);

    fireEvent.click(screen.getByRole('button', { name: 'Run health assessment' }));
    await waitFor(() => expect(screen.getByText(/90 days/)).toBeInTheDocument());
    expect(screen.getByText('HEALTHY')).toBeInTheDocument();
  });

  it('labels Battery resistance health as not capacity SOH', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockResolvedValue({
      ...BASE_RESULT,
      component_type: 'Battery',
      predicted_rul: 12,
      predicted_rul_unit: 'charge_cycles',
      health_indicators: [
        {
          name: 'resistance_health_indicator_pct',
          value: 55.6,
          unit: '%',
          note: 'Not capacity-based State of Health; capacity measurements are unavailable.',
        },
      ],
    });
    renderPanel('Battery', 13);

    fireEvent.click(screen.getByRole('button', { name: 'Run health assessment' }));
    await waitFor(() => expect(screen.getByText(/Resistance health: 55.6/)).toBeInTheDocument());
    expect(screen.getByText(/NOT capacity-based State of Health/i)).toBeInTheDocument();
  });

  it('shows an error without keeping a stale result', async () => {
    const mutateAsync = mockMutation();
    mutateAsync.mockRejectedValue(new Error('No Digital Twin state found'));
    renderPanel('Tire');

    fireEvent.click(screen.getByRole('button', { name: 'Run health assessment' }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('No Digital Twin state found'));
    expect(screen.queryByText(/Assessment result/)).not.toBeInTheDocument();
  });
});
