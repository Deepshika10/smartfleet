import type { Component } from '../types/api';
import type { SimulatorTickResult } from '../types/simulator';

/**
 * Pick the default component for a vehicle: Brake Pad first if present,
 * otherwise the first available component. Returns null when empty.
 */
export function pickDefaultComponent(components: Component[]): Component | null {
  if (components.length === 0) return null;
  return components.find((c) => c.component_type === 'Brake Pad') ?? components[0];
}

/**
 * Resolve a component selection only when the component exists and belongs
 * to the selected vehicle. Returns null for incomplete or mismatched IDs.
 */
export function resolveSelectedComponent(
  vehicleId: number | null,
  componentId: number | null,
  components: Component[],
): Component | null {
  if (vehicleId === null || componentId === null) return null;
  return (
    components.find(
      (c) => c.id === componentId && c.vehicle_id === vehicleId,
    ) ?? null
  );
}

/**
 * Return the last tick only if it was generated for the currently selected
 * vehicle/component pair; otherwise null to prevent stale cross-selection data.
 */
export function matchingLastTick(
  lastTick: SimulatorTickResult | null,
  vehicleId: number | null,
  componentId: number | null,
): SimulatorTickResult | null {
  if (
    !lastTick ||
    vehicleId === null ||
    componentId === null ||
    lastTick.vehicle_id !== vehicleId ||
    lastTick.component_id !== componentId
  ) {
    return null;
  }
  return lastTick;
}
