import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { DigitalTwin } from '../types/api';
import { ComponentHistoryTrend } from '../components/domain/ComponentHistoryTrend';

function state(overrides: Partial<DigitalTwin>): DigitalTwin {
  return {
    vehicle_id: 1,
    component_id: 10,
    health_score: 70,
    degradation_rate: 0.01,
    temperature: null,
    thickness: null,
    braking_frequency: null,
    mileage: 1000,
    status: 'HEALTHY',
    last_updated: '2026-01-01T00:00:00Z',
    component_type: 'Tire',
    degradation: { available: true, value: 0.01, metric: 'tread_depth_mm', unit: 'mm/1000km' },
    telemetry: { tread_depth_mm: 8 },
    ...overrides,
  };
}

describe('ComponentHistoryTrend', () => {
  it('plots the native degradation metric with correct units', () => {
    render(
      <ComponentHistoryTrend
        componentType="Tire"
        isLoading={false}
        isError={false}
        states={[
          state({ last_updated: '2026-01-03T00:00:00Z', telemetry: { tread_depth_mm: 6 } }),
          state({ last_updated: '2026-01-02T00:00:00Z', telemetry: { tread_depth_mm: 7 } }),
          state({ last_updated: '2026-01-01T00:00:00Z', telemetry: { tread_depth_mm: 8 } }),
        ]}
      />,
    );

    expect(screen.getByRole('img', { name: 'Tread Depth (mm) trend with 3 points' })).toBeInTheDocument();
    expect(screen.getByText('Tread Depth (mm)')).toBeInTheDocument();
  });

  it('falls back to health score when the native metric is unavailable', () => {
    render(
      <ComponentHistoryTrend
        componentType="Battery"
        isLoading={false}
        isError={false}
        states={[
          state({ last_updated: '2026-01-03T00:00:00Z', health_score: 60, degradation: { available: false, value: null, unit: null, metric: null }, telemetry: {} }),
          state({ last_updated: '2026-01-02T00:00:00Z', health_score: 70, degradation: { available: false, value: null, unit: null, metric: null }, telemetry: {} }),
        ]}
      />,
    );

    expect(screen.getByRole('img', { name: 'Health score (/100) trend with 2 points' })).toBeInTheDocument();
  });

  it('shows an empty state when no history exists', () => {
    render(<ComponentHistoryTrend componentType="Engine Oil" states={[]} isLoading={false} isError={false} />);
    expect(screen.getByText('No history yet')).toBeInTheDocument();
  });

  it('does not fabricate a trend from a single or non-finite point', () => {
    render(
      <ComponentHistoryTrend
        componentType="Tire"
        isLoading={false}
        isError={false}
        states={[state({ health_score: null, degradation: { available: false, value: null, unit: null, metric: null }, telemetry: {} })]}
      />,
    );
    expect(screen.getByText('Not enough history to plot a trend')).toBeInTheDocument();
  });

  it('handles a history API error', () => {
    render(
      <ComponentHistoryTrend
        componentType="Brake Pad"
        states={undefined}
        isLoading={false}
        isError
        onRetry={() => undefined}
      />,
    );
    expect(screen.getByText('History unavailable')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  });
});
