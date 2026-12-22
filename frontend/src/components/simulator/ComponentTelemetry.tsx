import type { SensorReading } from '../../api/sensorReadings';
import type { SimulatorTickResult } from '../../types/simulator';
import { formatDate, formatNumber } from '../../utils/formatters';
import { getComponentMeta, type ComponentFieldMeta } from '../../utils/componentMeta';
import { Card } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';
import { Loading } from '../ui/Loading';

type TelemetryRecord = {
  [key: string]: number | string | null | undefined;
  timestamp?: string | null;
};

function formatFieldValue(field: ComponentFieldMeta, value: unknown): string {
  if (typeof value === 'number') {
    return `${formatNumber(value, field.digits)}${field.unit ? ` ${field.unit}` : ''}`;
  }
  if (typeof value === 'string' && value !== '') {
    return field.unit ? `${value} ${field.unit}` : value;
  }
  return '—';
}

export function fieldValue(field: ComponentFieldMeta, record: TelemetryRecord): string {
  return formatFieldValue(field, record[field.key]);
}

interface ComponentTelemetryProps {
  readings: SensorReading[] | undefined;
  lastTick: SimulatorTickResult | null;
  componentType: string | null;
  isLoading: boolean;
  isError: boolean;
}

/** Latest-reading snapshot + recent-readings table for any component type. */
export function ComponentTelemetry({
  readings,
  lastTick,
  componentType,
  isLoading,
  isError,
}: ComponentTelemetryProps) {
  const meta = getComponentMeta(componentType);

  if (isLoading) {
    return (
      <Card title="Live telemetry" description="Latest persisted sensor snapshot for the selected component.">
        <Loading label="Loading telemetry…" />
      </Card>
    );
  }
  if (isError) {
    return (
      <Card title="Live telemetry" description="Latest persisted sensor snapshot for the selected component.">
        <EmptyState title="Failed to load telemetry" description="Could not retrieve sensor readings." />
      </Card>
    );
  }

  const rows = readings ?? [];
  const latestReading = rows.length > 0 ? rows[rows.length - 1] : null;
  const display = (lastTick ?? latestReading ?? null) as unknown as TelemetryRecord | null;

  const fieldCount = meta.displayFields.length;
  const gridCols =
    fieldCount <= 2
      ? 'sm:grid-cols-2'
      : fieldCount === 3
        ? 'sm:grid-cols-3'
        : fieldCount === 4
          ? 'sm:grid-cols-4'
          : 'sm:grid-cols-3 xl:grid-cols-6';

  return (
    <Card title="Live telemetry" description={`Latest ${meta.type} snapshot for the selected component.`}>
      {!display ? (
        <EmptyState title="No telemetry yet" description="Start the simulator or run the batch simulator to generate readings." />
      ) : (
        <div className={`grid grid-cols-2 gap-4 ${gridCols}`}>
          {meta.displayFields.map((field) => (
            <div key={field.key}>
              <p className="text-xs text-slate-500 dark:text-slate-400">{field.label}</p>
              <p className="mt-1 text-lg font-semibold">{fieldValue(field, display)}</p>
            </div>
          ))}
          <div className="sm:col-span-2">
            <p className="text-xs text-slate-500 dark:text-slate-400">Reading timestamp</p>
            <p className="mt-1 text-sm font-medium">{formatDate(display.timestamp ?? null)}</p>
          </div>
        </div>
      )}
    </Card>
  );
}

interface ComponentReadingsTableProps {
  readings: SensorReading[] | undefined;
  componentType: string | null;
}

/** Chronological recent-readings table with per-type columns. */
export function ComponentReadingsTable({ readings, componentType }: ComponentReadingsTableProps) {
  const meta = getComponentMeta(componentType);
  const rows = [...(readings ?? [])].reverse().map((r) => r as unknown as TelemetryRecord);

  return (
    <Card title="Recent telemetry" description={`Latest persisted readings for the selected ${meta.type.toLowerCase()} component.`}>
      {rows.length === 0 ? (
        <EmptyState title="No telemetry" description="No sensor readings are available for this component yet." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
              <tr>
                <th className="pb-2">Timestamp</th>
                {meta.displayFields.map((field) => (
                  <th key={field.key} className="pb-2">
                    {field.label}
                    {field.unit ? ` (${field.unit})` : ''}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="py-2">{formatDate(r.timestamp)}</td>
                  {meta.displayFields.map((field) => (
                    <td key={field.key} className="py-2">
                      {fieldValue(field, r as unknown as TelemetryRecord)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
