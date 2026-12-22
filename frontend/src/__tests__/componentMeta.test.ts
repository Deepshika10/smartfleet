import { describe, expect, it } from 'vitest';

import type { SensorReading } from '../api/sensorReadings';
import {
  COMPONENT_META,
  getComponentMeta,
  knownComponentTypes,
} from '../utils/componentMeta';

const SENSOR_READING_KEYS = new Set<keyof SensorReading>([
  'id',
  'vehicle_id',
  'component_id',
  'timestamp',
  'temperature',
  'thickness',
  'braking_frequency',
  'mileage',
  'tread_depth_mm',
  'tire_pressure_psi',
  'tire_temperature_c',
  'alignment_status',
  'oil_temperature_c',
  'oil_viscosity_cst',
  'oil_pressure_bar',
  'oil_contamination_pct',
  'engine_hours',
  'state_of_charge_pct',
  'battery_temperature_c',
  'charge_cycles',
  'internal_resistance_mohm',
  'voltage_v',
]);

describe('componentMeta', () => {
  it('covers all four component types', () => {
    expect(knownComponentTypes()).toEqual([
      'Brake Pad',
      'Tire',
      'Engine Oil',
      'Battery',
    ]);
    expect(Object.keys(COMPONENT_META).sort()).toEqual(
      [...knownComponentTypes()].sort(),
    );
  });

  it('all four component types support predictions', () => {
    for (const type of knownComponentTypes()) {
      expect(getComponentMeta(type).supportsPredictions).toBe(true);
    }
  });

  it('references only real SensorReading fields', () => {
    for (const type of knownComponentTypes()) {
      const meta = getComponentMeta(type);
      const keys = [
        ...meta.displayFields.map((f) => f.key),
        ...meta.sparklineKeys,
        meta.trendKey,
      ];
      expect(keys.length).toBeGreaterThan(0);
      for (const key of keys) {
        expect(
          SENSOR_READING_KEYS.has(key as keyof SensorReading),
          `${type}: unknown field ${key}`,
        ).toBe(true);
      }
      // Every display field has a label; numeric formatting metadata present.
      for (const field of meta.displayFields) {
        expect(field.label.length).toBeGreaterThan(0);
        expect(typeof field.digits).toBe('number');
      }
      expect(meta.trendLabel.length).toBeGreaterThan(0);
    }
  });

  it('falls back to Brake Pad for unknown types', () => {
    expect(getComponentMeta('Warp Drive').type).toBe('Brake Pad');
    expect(getComponentMeta(undefined).type).toBe('Brake Pad');
    expect(getComponentMeta(null).type).toBe('Brake Pad');
  });
});
