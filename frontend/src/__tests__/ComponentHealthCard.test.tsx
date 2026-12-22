import { cleanup, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { DigitalTwinOverviewComponent } from '../types/api';
import { ComponentHealthCard } from '../components/domain/ComponentHealthCard';

function entry(overrides: Partial<DigitalTwinOverviewComponent>): DigitalTwinOverviewComponent {
  return {
    component_id: 1,
    component_type: 'Brake Pad',
    component_serial_number: 'SN-1',
    has_state: true,
    health_score: 80,
    health_status: 'HEALTHY',
    health_confidence: 'HIGH',
    status: 'HEALTHY',
    degradation: {
      available: true,
      value: 0.0012,
      metric: 'thickness',
      unit: 'mm/km',
      basis: 'brake_formula',
    },
    health_indicators: [],
    abnormal_flags: [],
    data_sufficiency: { accepted_count: 10 },
    quality_flags: [],
    last_updated: '2026-01-03T00:00:00Z',
    ...overrides,
  };
}

function renderCard(overrides: Partial<DigitalTwinOverviewComponent>, onSelect?: () => void) {
  const value = entry(overrides);
  render(<ComponentHealthCard entry={value} onSelect={onSelect ? () => onSelect() : undefined} />);
  const heading = screen.getByRole('heading', { name: value.component_type }).closest('section');
  if (!heading) throw new Error('card not found');
  return within(heading as HTMLElement);
}

describe('ComponentHealthCard', () => {
  it('renders all four component types with health status and confidence', () => {
    const cases = [
      { component_type: 'Brake Pad', health_score: 82.5, health_status: 'HEALTHY', health_confidence: 'HIGH' },
      { component_type: 'Tire', health_score: 55, health_status: 'WARNING', health_confidence: 'MEDIUM' },
      { component_type: 'Engine Oil', health_score: 71, health_status: 'GOOD', health_confidence: 'LOW' },
      { component_type: 'Battery', health_score: 31, health_status: 'CRITICAL', health_confidence: 'MEDIUM' },
    ];
    for (const item of cases) {
      const card = renderCard(item);
      expect(card.getByText(item.health_status === 'INSUFFICIENT_DATA' ? 'Insufficient data' : item.health_status)).toBeInTheDocument();
      expect(card.getByText(item.health_confidence)).toBeInTheDocument();
      expect(card.getByText(/Health score/)).toBeInTheDocument();
      cleanup();
    }
  });

  it('shows nullable health score and confidence without fabricating zero', () => {
    const card = renderCard({
      health_score: null,
      health_confidence: null,
      health_status: 'INSUFFICIENT_DATA',
      status: 'INSUFFICIENT_DATA',
      degradation: { available: false, value: null, metric: null, unit: null, reason: 'insufficient_readings' },
    });

    expect(card.getByText('Insufficient data')).toBeInTheDocument();
    expect(card.getByText('Insufficient telemetry for a health score')).toBeInTheDocument();
    expect(card.getAllByText('Not available').length).toBeGreaterThanOrEqual(2);
    expect(card.queryByText('0')).not.toBeInTheDocument();
  });

  it('shows component-specific native degradation units', () => {
    const tire = renderCard({
      component_type: 'Tire',
      degradation: { available: true, value: 0.012, metric: 'tread_depth_mm', unit: 'mm/1000km' },
    });
    expect(tire.getByText(/mm\/1000km/)).toBeInTheDocument();

    const battery = renderCard({
      component_type: 'Battery',
      degradation: { available: true, value: 0.02, metric: 'internal_resistance_mohm', unit: 'mΩ/1000 cycles' },
    });
    expect(battery.getByText(/mΩ\/1000 cycles/)).toBeInTheDocument();
  });

  it('shows missing Digital Twin states explicitly', () => {
    const card = renderCard({
      has_state: false,
      health_score: null,
      health_status: null,
      health_confidence: null,
      status: null,
      degradation: { available: false, value: null, metric: null, unit: null, reason: 'no_digital_twin_state' },
      last_updated: null,
    });

    expect(card.getByText('No Digital Twin state')).toBeInTheDocument();
    expect(card.getByText('Unknown')).toBeInTheDocument();
  });

  it('shows health indicators and abnormal warnings', () => {
    const card = renderCard({
      component_type: 'Tire',
      health_indicators: [{ name: 'tread_margin_mm', value: 3.25, unit: 'mm' }],
      abnormal_flags: [
        { code: 'pressure_low', severity: 'medium', metric: 'tire_pressure_psi', value: 25, threshold: 28, message: 'Tire pressure below threshold.' },
      ],
    });

    expect(card.getByText('Tread Margin (mm)')).toBeInTheDocument();
    expect(card.getByText('3.25 mm')).toBeInTheDocument();
    expect(card.getByText('pressure_low')).toBeInTheDocument();
    expect(card.getByText('Tire pressure below threshold.')).toBeInTheDocument();
  });

  it('is keyboard/click selectable for the unified dashboard', () => {
    const onSelect = vi.fn();
    renderCard({ component_id: 7, component_type: 'Battery' }, onSelect);
    const card = screen.getByRole('button');
    card.click();
    expect(onSelect).toHaveBeenCalledTimes(1);
  });
});
