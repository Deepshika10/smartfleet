import { describe, expect, it } from 'vitest';

import type { Component } from '../types/api';
import type { SimulatorTickResult } from '../types/simulator';
import {
  matchingLastTick,
  pickDefaultComponent,
  resolveSelectedComponent,
} from '../utils/componentSelection';

function makeComponent(
  id: number,
  vehicleId: number,
  componentType: string,
): Component {
  return {
    id,
    vehicle_id: vehicleId,
    component_type: componentType,
    component_serial_number: `SN-${id}`,
    current_status: 'active',
    installation_date: '2026-01-01',
    created_at: '2026-01-01T00:00:00Z',
  };
}

const VEHICLE_1_COMPONENTS = [
  makeComponent(11, 1, 'Tire'),
  makeComponent(12, 1, 'Brake Pad'),
  makeComponent(13, 1, 'Engine Oil'),
  makeComponent(14, 1, 'Battery'),
];

const VEHICLE_2_COMPONENTS = [
  makeComponent(21, 2, 'Battery'),
  makeComponent(22, 2, 'Tire'),
  makeComponent(23, 2, 'Engine Oil'),
  makeComponent(24, 2, 'Brake Pad'),
];

describe('componentSelection helpers', () => {
  it('picks Brake Pad first regardless of list order', () => {
    expect(pickDefaultComponent(VEHICLE_1_COMPONENTS)?.id).toBe(12);
    expect(pickDefaultComponent(VEHICLE_2_COMPONENTS)?.id).toBe(24);
  });

  it('falls back to the first component when no Brake Pad exists', () => {
    const noBrake = [
      makeComponent(31, 3, 'Tire'),
      makeComponent(32, 3, 'Engine Oil'),
    ];
    expect(pickDefaultComponent(noBrake)?.id).toBe(31);
  });

  it('returns null for an empty component list', () => {
    expect(pickDefaultComponent([])).toBeNull();
  });

  it('resolves only a component that belongs to the selected vehicle', () => {
    expect(
      resolveSelectedComponent(1, 12, VEHICLE_1_COMPONENTS)?.component_type,
    ).toBe('Brake Pad');
    expect(resolveSelectedComponent(2, 12, VEHICLE_1_COMPONENTS)).toBeNull();
    expect(resolveSelectedComponent(1, 24, VEHICLE_2_COMPONENTS)).toBeNull();
    expect(resolveSelectedComponent(null, 12, VEHICLE_1_COMPONENTS)).toBeNull();
    expect(resolveSelectedComponent(1, null, VEHICLE_1_COMPONENTS)).toBeNull();
  });

  it('returns a last tick only when it matches both selected IDs', () => {
    const tick = {
      reading_id: 1,
      vehicle_id: 1,
      component_id: 12,
      timestamp: '2026-12-15T10:00:00Z',
      mileage: 100,
      reading_count: 1,
      has_enough_for_lstm: false,
      profile: 'moderate',
      scenario: 'normal',
    } as SimulatorTickResult;

    expect(matchingLastTick(tick, 1, 12)).toBe(tick);
    expect(matchingLastTick(tick, 1, 13)).toBeNull();
    expect(matchingLastTick(tick, 2, 12)).toBeNull();
    expect(matchingLastTick(tick, null, null)).toBeNull();
    expect(matchingLastTick(null, 1, 12)).toBeNull();
  });

  it('keeps Brake Pad default consistent across vehicle switches', () => {
    expect(pickDefaultComponent(VEHICLE_1_COMPONENTS)?.id).toBe(12);
    expect(pickDefaultComponent(VEHICLE_2_COMPONENTS)?.id).toBe(24);
  });
});
