/** Canonical per-component display metadata for the four fleet components.
 *
 * Single source of truth for which telemetry fields each component type
 * shows in the simulator, fleet views, and charts. Mirrors the backend
 * component registry (Brake Pad, Tire, Engine Oil, Battery operational).
 * All four components support prediction workflows: Brake Pad via its
 * existing pipeline and Tire/Engine Oil/Battery via the additive component
 * prediction endpoint.
 */

export type ComponentType =
  | 'Brake Pad'
  | 'Tire'
  | 'Engine Oil'
  | 'Battery';

export interface ComponentFieldMeta {
  /** Key on SensorReading / SimulatorTickResult. */
  key: string;
  label: string;
  unit: string;
  digits: number;
}

export interface ComponentMeta {
  type: ComponentType;
  /** Fields shown in the telemetry snapshot + table, in order. */
  displayFields: ComponentFieldMeta[];
  /** Metric keys plotted as sparklines. */
  sparklineKeys: string[];
  /** Metric plotted in the degradation/trend chart. */
  trendKey: string;
  trendLabel: string;
  trendUnit: string;
  /** Whether brake-pad predictive ML features are available. */
  supportsPredictions: boolean;
}

export const COMPONENT_META: Record<ComponentType, ComponentMeta> = {
  'Brake Pad': {
    type: 'Brake Pad',
    displayFields: [
      { key: 'temperature', label: 'Temperature', unit: '°C', digits: 1 },
      { key: 'thickness', label: 'Thickness', unit: 'mm', digits: 2 },
      { key: 'braking_frequency', label: 'Braking frequency', unit: '', digits: 0 },
      { key: 'mileage', label: 'Mileage', unit: 'km', digits: 0 },
    ],
    sparklineKeys: ['temperature', 'braking_frequency', 'mileage'],
    trendKey: 'thickness',
    trendLabel: 'Brake-pad thickness degradation',
    trendUnit: 'mm',
    supportsPredictions: true,
  },
  Tire: {
    type: 'Tire',
    displayFields: [
      { key: 'tread_depth_mm', label: 'Tread depth', unit: 'mm', digits: 2 },
      { key: 'tire_pressure_psi', label: 'Pressure', unit: 'psi', digits: 1 },
      { key: 'tire_temperature_c', label: 'Temperature', unit: '°C', digits: 1 },
      { key: 'alignment_status', label: 'Alignment', unit: '', digits: 0 },
      { key: 'mileage', label: 'Mileage', unit: 'km', digits: 0 },
    ],
    sparklineKeys: ['tread_depth_mm', 'tire_pressure_psi', 'mileage'],
    trendKey: 'tread_depth_mm',
    trendLabel: 'Tire tread degradation',
    trendUnit: 'mm',
    supportsPredictions: true,
  },
  'Engine Oil': {
    type: 'Engine Oil',
    displayFields: [
      { key: 'oil_temperature_c', label: 'Temperature', unit: '°C', digits: 1 },
      { key: 'oil_viscosity_cst', label: 'Viscosity', unit: 'cSt', digits: 2 },
      { key: 'oil_pressure_bar', label: 'Pressure', unit: 'bar', digits: 2 },
      { key: 'oil_contamination_pct', label: 'Contamination', unit: '%', digits: 1 },
      { key: 'engine_hours', label: 'Engine hours', unit: 'h', digits: 1 },
      { key: 'mileage', label: 'Mileage', unit: 'km', digits: 0 },
    ],
    sparklineKeys: ['oil_viscosity_cst', 'oil_contamination_pct', 'mileage'],
    trendKey: 'oil_viscosity_cst',
    trendLabel: 'Engine oil viscosity trend',
    trendUnit: 'cSt',
    supportsPredictions: true,
  },
  Battery: {
    type: 'Battery',
    displayFields: [
      { key: 'state_of_charge_pct', label: 'State of charge', unit: '%', digits: 1 },
      { key: 'battery_temperature_c', label: 'Temperature', unit: '°C', digits: 1 },
      { key: 'charge_cycles', label: 'Charge cycles', unit: 'EFC', digits: 2 },
      { key: 'internal_resistance_mohm', label: 'Resistance', unit: 'mΩ', digits: 2 },
      { key: 'voltage_v', label: 'Voltage', unit: 'V', digits: 1 },
      { key: 'mileage', label: 'Mileage', unit: 'km', digits: 0 },
    ],
    sparklineKeys: ['state_of_charge_pct', 'voltage_v', 'mileage'],
    trendKey: 'state_of_charge_pct',
    trendLabel: 'Battery state-of-charge trend',
    trendUnit: '%',
    supportsPredictions: true,
  },
};

const KNOWN_TYPES: ComponentType[] = ['Brake Pad', 'Tire', 'Engine Oil', 'Battery'];

/** Metadata for a component type, falling back to Brake Pad for unknown types. */
export function getComponentMeta(componentType: string | null | undefined): ComponentMeta {
  if (componentType === 'Tire' || componentType === 'Engine Oil' || componentType === 'Battery') {
    return COMPONENT_META[componentType];
  }
  return COMPONENT_META['Brake Pad'];
}

export function knownComponentTypes(): ComponentType[] {
  return [...KNOWN_TYPES];
}
