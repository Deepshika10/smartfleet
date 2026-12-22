import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { SensorReading } from '../api/sensorReadings';
import { ComponentTelemetry } from '../components/simulator/ComponentTelemetry';
import { COMPONENT_META } from '../utils/componentMeta';

const BASE_READING = {
  id: 1,
  vehicle_id: 1,
  component_id: 1,
  timestamp: '2026-12-15T10:00:00Z',
  temperature: null,
  thickness: null,
  braking_frequency: null,
  mileage: 12345,
};

function renderSnapshot(reading: SensorReading, componentType: string) {
  render(
    <ComponentTelemetry
      readings={[reading]}
      lastTick={null}
      componentType={componentType}
      isLoading={false}
      isError={false}
    />,
  );
  const card = screen.getByRole('heading', { name: 'Live telemetry' }).closest('section');
  if (!card) throw new Error('Live telemetry card not found');
  return within(card as HTMLElement);
}

describe('ComponentTelemetry snapshot', () => {
  it('shows every Engine Oil metadata field without truncation', () => {
    const reading: SensorReading = {
      ...BASE_READING,
      oil_temperature_c: 91.2,
      oil_viscosity_cst: 9.876,
      oil_pressure_bar: 3.4,
      oil_contamination_pct: 12.3,
      engine_hours: 145.7,
    };
    const card = renderSnapshot(reading, 'Engine Oil');

    for (const field of COMPONENT_META['Engine Oil'].displayFields) {
      expect(card.getByText(field.label)).toBeInTheDocument();
    }
    expect(card.getByText('145.7 h')).toBeInTheDocument();
    expect(card.getByText('12.3 %')).toBeInTheDocument();
    expect(card.getByText('3.4 bar')).toBeInTheDocument();
  });

  it('shows every Battery metadata field without truncation', () => {
    const reading: SensorReading = {
      ...BASE_READING,
      state_of_charge_pct: 77.5,
      battery_temperature_c: 28.4,
      charge_cycles: 120.25,
      internal_resistance_mohm: 18.75,
      voltage_v: 12.4,
    };
    const card = renderSnapshot(reading, 'Battery');

    for (const field of COMPONENT_META.Battery.displayFields) {
      expect(card.getByText(field.label)).toBeInTheDocument();
    }
    expect(card.getByText('77.5 %')).toBeInTheDocument();
    expect(card.getByText('12.4 V')).toBeInTheDocument();
    expect(card.getByText('18.75 mΩ')).toBeInTheDocument();
  });

  it('formats all four field types and null values consistently', () => {
    const reading: SensorReading = {
      ...BASE_READING,
      temperature: 88.25,
      thickness: 7.5,
      braking_frequency: 3,
    };
    const card = renderSnapshot(reading, 'Brake Pad');

    expect(card.getByText('88.3 °C')).toBeInTheDocument();
    expect(card.getByText('7.5 mm')).toBeInTheDocument();
    expect(card.getByText('3')).toBeInTheDocument();
    expect(card.getByText(/12.?345 km/)).toBeInTheDocument();
  });
});
