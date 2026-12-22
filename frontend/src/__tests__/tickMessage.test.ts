import { describe, expect, it } from 'vitest';

import { formatTickMessage } from '../utils/tickMessage';

describe('formatTickMessage', () => {
  it('formats brake ticks as before', () => {
    expect(
      formatTickMessage({
        reading_id: 7,
        vehicle_id: 1,
        component_id: 2,
        temperature: 70.123,
        thickness: 9.456,
        braking_frequency: 10,
        mileage: 100,
        timestamp: '2026-01-01T00:00:00',
        reading_count: 3,
        has_enough_for_lstm: false,
        profile: 'moderate',
        scenario: 'normal',
      })
    ).toBe('Reading 7: thickness 9.46 mm, temp 70.1 °C');
  });

  it('formats tire ticks without crashing', () => {
    const msg = formatTickMessage({
      reading_id: 9,
      vehicle_id: 1,
      component_id: 2,
      mileage: 100,
      timestamp: '2026-01-01T00:00:00',
      reading_count: 3,
      has_enough_for_lstm: false,
      tread_depth_mm: 6.54321,
      tire_pressure_psi: 32,
      tire_temperature_c: 41.567,
      alignment_status: 'SUSPECT',
      profile: 'moderate',
      scenario: 'normal',
    } as never);
    expect(msg).toContain('Reading 9');
    expect(msg).toContain('6.54 mm');
    expect(msg).toContain('SUSPECT');
  });

  it('formats engine oil ticks without crashing', () => {
    const msg = formatTickMessage({
      reading_id: 11,
      vehicle_id: 1,
      component_id: 2,
      mileage: 5000,
      timestamp: '2026-01-01T00:00:00',
      reading_count: 3,
      has_enough_for_lstm: false,
      oil_temperature_c: 95.456,
      oil_viscosity_cst: 11.234,
      oil_pressure_bar: 3.876,
      oil_contamination_pct: 5.25,
      engine_hours: 100.5,
      profile: 'moderate',
      scenario: 'normal',
    } as never);
    expect(msg).toContain('Reading 11');
    expect(msg).toContain('11.23 cSt');
    expect(msg).toContain('95.5 °C');
    expect(msg).toContain('5.3 %');
  });

  it('formats battery ticks without crashing', () => {
    const msg = formatTickMessage({
      reading_id: 13,
      vehicle_id: 1,
      component_id: 2,
      mileage: 12000,
      timestamp: '2026-01-01T00:00:00',
      reading_count: 5,
      has_enough_for_lstm: false,
      state_of_charge_pct: 78.45,
      battery_temperature_c: 32.75,
      charge_cycles: 12.5,
      internal_resistance_mohm: 46.2,
      voltage_v: 398.44,
      profile: 'moderate',
      scenario: 'normal',
    } as never);
    expect(msg).toContain('Reading 13');
    expect(msg).toContain('78.5 %');
    expect(msg).toContain('32.8 °C');
    expect(msg).toContain('398.4 V');
  });

  it('formats all four component tick types distinctly', () => {
    const brake = formatTickMessage({
      reading_id: 1, vehicle_id: 1, component_id: 1, temperature: 70,
      thickness: 9.5, braking_frequency: 10, mileage: 100,
      timestamp: '2026-01-01T00:00:00', reading_count: 1,
      has_enough_for_lstm: false, profile: 'moderate', scenario: 'normal',
    });
    const tire = formatTickMessage({
      reading_id: 2, vehicle_id: 1, component_id: 2, mileage: 100,
      timestamp: '2026-01-01T00:00:00', reading_count: 1,
      has_enough_for_lstm: false, tread_depth_mm: 6.5,
      profile: 'moderate', scenario: 'normal',
    } as never);
    const oil = formatTickMessage({
      reading_id: 3, vehicle_id: 1, component_id: 3, mileage: 100,
      timestamp: '2026-01-01T00:00:00', reading_count: 1,
      has_enough_for_lstm: false, oil_viscosity_cst: 11.5,
      profile: 'moderate', scenario: 'normal',
    } as never);
    const battery = formatTickMessage({
      reading_id: 4, vehicle_id: 1, component_id: 4, mileage: 100,
      timestamp: '2026-01-01T00:00:00', reading_count: 1,
      has_enough_for_lstm: false, state_of_charge_pct: 80,
      profile: 'moderate', scenario: 'normal',
    } as never);
    expect(brake).toContain('thickness');
    expect(tire).toContain('tread');
    expect(oil).toContain('viscosity');
    expect(battery).toContain('SoC');
    expect(new Set([brake, tire, oil, battery]).size).toBe(4);
  });

  it('handles missing values gracefully', () => {
    const msg = formatTickMessage({
      reading_id: 1,
      vehicle_id: 1,
      component_id: 2,
      mileage: 0,
      timestamp: '',
      reading_count: 1,
      has_enough_for_lstm: false,
      profile: 'x',
      scenario: 'normal',
    } as never);
    expect(typeof msg).toBe('string');
    expect(msg).toContain('Reading 1');
  });
});
