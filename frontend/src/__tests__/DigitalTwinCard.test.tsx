import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { DigitalTwin } from '../types/api';
import { DigitalTwinCard } from '../components/domain/DigitalTwinCard';

function twin(overrides: Partial<DigitalTwin>): DigitalTwin {
  return {
    vehicle_id: 1,
    component_id: 10,
    health_score: 82.5,
    degradation_rate: 0.0012,
    temperature: 60,
    thickness: 8,
    braking_frequency: 10,
    mileage: 1000,
    status: 'HEALTHY',
    last_updated: '2026-01-03T00:00:00Z',
    component_type: 'Brake Pad',
    degradation: { available: true, value: 0.0012, metric: 'thickness', unit: 'mm/km' },
    health_indicators: [],
    abnormal_flags: [],
    ...overrides,
  };
}

function renderCard(data: DigitalTwin | { error: string }) {
  render(
    <DigitalTwinCard
      data={data}
      isLoading={false}
      isError={false}
      onRetry={() => undefined}
      onRefresh={() => undefined}
      refreshing={false}
    />,
  );
}

describe('DigitalTwinCard', () => {
  it('preserves Brake Pad fields and units', () => {
    renderCard(twin({}));
    expect(screen.getByText('82.5')).toBeInTheDocument();
    expect(screen.getByText('Temperature')).toBeInTheDocument();
    expect(screen.getByText('60 °C')).toBeInTheDocument();
    expect(screen.getByText('8 mm')).toBeInTheDocument();
    expect(screen.getByText(/mm\/km/)).toBeInTheDocument();
  });

  it('renders component-specific telemetry for non-Brake components', () => {
    renderCard(
      twin({
        component_type: 'Tire',
        health_score: null,
        health_status: 'INSUFFICIENT_DATA',
        status: 'INSUFFICIENT_DATA',
        degradation: { available: false, value: null, metric: null, unit: null, reason: 'insufficient_readings' },
        telemetry: { tread_depth_mm: 7.5, tire_pressure_psi: 32, tire_temperature_c: 25, alignment_status: 'OK', mileage: 1234 },
      }),
    );

    expect(screen.getByText('Insufficient data')).toBeInTheDocument();
    expect(screen.getByText('Tread depth')).toBeInTheDocument();
    expect(screen.getByText('7.5 mm')).toBeInTheDocument();
    expect(screen.getByText('OK')).toBeInTheDocument();
    expect(screen.getAllByText('Not available').length).toBeGreaterThan(0);
  });

  it('shows native degradation unit and confidence when available', () => {
    renderCard(
      twin({
        component_type: 'Battery',
        health_confidence: 'MEDIUM',
        degradation: { available: true, value: 0.02, metric: 'internal_resistance_mohm', unit: 'mΩ/1000 cycles' },
        telemetry: { internal_resistance_mohm: 55.2, state_of_charge_pct: 80, charge_cycles: 120 },
      }),
    );

    expect(screen.getByText('Confidence: MEDIUM')).toBeInTheDocument();
    expect(screen.getByText(/mΩ\/1000 cycles/)).toBeInTheDocument();
  });

  it('handles missing Digital Twin state', () => {
    renderCard({ error: 'Digital Twin state not found' });
    expect(screen.getByText('No Digital Twin state')).toBeInTheDocument();
  });

  it('shows health indicators and abnormal warnings', () => {
    renderCard(
      twin({
        component_type: 'Tire',
        health_indicators: [{ name: 'tread_margin_mm', value: 3.25, unit: 'mm' }],
        abnormal_flags: [
          { code: 'pressure_low', severity: 'high', metric: 'tire_pressure_psi', value: 25, threshold: 28, message: 'Pressure below threshold.' },
        ],
      }),
    );
    expect(screen.getByText('Tread Margin (mm)')).toBeInTheDocument();
    expect(screen.getByText('pressure_low')).toBeInTheDocument();
    expect(screen.getByText('Pressure below threshold.')).toBeInTheDocument();
  });
});
