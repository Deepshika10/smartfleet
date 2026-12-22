import type { SimulatorTickResult } from '../types/simulator';

function fmt(value: number | undefined, digits: number, suffix: string): string {
  if (typeof value !== 'number' || Number.isNaN(value)) return `— ${suffix}`.trim();
  return `${value.toFixed(digits)} ${suffix}`.trim();
}

/** Build a session event message for a completed tick without crashing on
 * missing fields (tire ticks omit Brake Pad-specific fields). */
export function formatTickMessage(result: SimulatorTickResult): string {
  if (
    typeof result.state_of_charge_pct === 'number' &&
    !Number.isNaN(result.state_of_charge_pct)
  ) {
    const parts = [
      `Reading ${result.reading_id}`,
      `SoC ${fmt(result.state_of_charge_pct, 1, '%')}`,
    ];
    if (typeof result.battery_temperature_c === 'number') {
      parts.push(`temp ${fmt(result.battery_temperature_c, 1, '°C')}`);
    }
    if (typeof result.voltage_v === 'number') {
      parts.push(`voltage ${fmt(result.voltage_v, 1, 'V')}`);
    }
    return parts.join('; ');
  }
  if (
    typeof result.oil_viscosity_cst === 'number' &&
    !Number.isNaN(result.oil_viscosity_cst)
  ) {
    const parts = [
      `Reading ${result.reading_id}`,
      `viscosity ${fmt(result.oil_viscosity_cst, 2, 'cSt')}`,
    ];
    if (typeof result.oil_temperature_c === 'number') {
      parts.push(`temp ${fmt(result.oil_temperature_c, 1, '°C')}`);
    }
    if (typeof result.oil_contamination_pct === 'number') {
      parts.push(`contamination ${fmt(result.oil_contamination_pct, 1, '%')}`);
    }
    return parts.join('; ');
  }
  if (
    typeof result.tread_depth_mm === 'number' &&
    !Number.isNaN(result.tread_depth_mm)
  ) {
    const parts = [
      `Reading ${result.reading_id}`,
      `tread ${fmt(result.tread_depth_mm, 2, 'mm')}`,
    ];
    if (typeof result.tire_temperature_c === 'number') {
      parts.push(`temp ${fmt(result.tire_temperature_c, 1, '°C')}`);
    }
    if (result.alignment_status) {
      parts.push(`alignment ${result.alignment_status}`);
    }
    return parts.join('; ');
  }
  const thickness =
    typeof result.thickness === 'number' && !Number.isNaN(result.thickness)
      ? `${result.thickness.toFixed(2)} mm`
      : '— mm';
  const temperature =
    typeof result.temperature === 'number' && !Number.isNaN(result.temperature)
      ? `${result.temperature.toFixed(1)} °C`
      : '— °C';
  return `Reading ${result.reading_id}: thickness ${thickness}, temp ${temperature}`;
}
