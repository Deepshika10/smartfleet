import { useEffect, useState } from 'react';

import { useComponents } from '../hooks/useComponents';
import { useDigitalTwin, useRefreshDigitalTwin } from '../hooks/useDigitalTwin';
import { useSensorReadings } from '../hooks/useSensorReadings';
import { useSimulator } from '../hooks/useSimulator';
import { useVehicles } from '../hooks/useVehicles';
import { fetchSimulatorConfig } from '../api/simulator';
import type { SimulatorConfigVehicle } from '../types/simulator';
import { useQuery } from '@tanstack/react-query';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { EmptyState } from '../components/ui/EmptyState';
import { Loading } from '../components/ui/Loading';
import { PageHeader } from '../components/ui/PageHeader';
import { EventTimeline } from '../components/simulator/EventTimeline';
import { TelemetrySparklines } from '../components/simulator/TelemetrySparklines';
import { TelemetryChart } from '../components/simulator/TelemetryChart';
import {
  ComponentReadingsTable,
  ComponentTelemetry,
} from '../components/simulator/ComponentTelemetry';
import { parseUtcDate } from '../utils/formatters';
import { getComponentMeta } from '../utils/componentMeta';
import {
  matchingLastTick,
  pickDefaultComponent,
  resolveSelectedComponent,
} from '../utils/componentSelection';

const SPEEDS = [
  { label: 'Slow (10s)', value: 10000 },
  { label: 'Normal (5s)', value: 5000 },
  { label: 'Fast (2s)', value: 2000 },
];

export default function SimulatorPage() {
  const configQuery = useQuery({ queryKey: ['simulator', 'config'], queryFn: fetchSimulatorConfig, staleTime: 60_000 });
  const vehicles = useVehicles();
  const components = useComponents();

  const [selectedVehicleId, setSelectedVehicleId] = useState<number | null>(null);
  const [selectedComponentId, setSelectedComponentId] = useState<number | null>(null);
  const [scenario, setScenario] = useState('normal');
  const [speed, setSpeed] = useState(5000);
  const [maxTicks, setMaxTicks] = useState(20);

  const configVehicles = configQuery.data?.vehicles ?? [];
  const dbVehicles = vehicles.data ?? [];
  const mapped = configVehicles
    .map((cv) => ({ config: cv, db: dbVehicles.find((v) => v.vehicle_id === cv.vehicle_id) }))
    .filter((x): x is { config: SimulatorConfigVehicle; db: NonNullable<typeof x.db> } => Boolean(x.db));

  useEffect(() => {
    if (selectedVehicleId === null && mapped.length > 0) {
      setSelectedVehicleId(mapped[0].db.id);
    }
  }, [mapped, selectedVehicleId]);

  const selectedMapping = mapped.find((m) => m.db.id === selectedVehicleId) ?? null;
  const selectedConfig = selectedMapping?.config ?? null;
  const profile = selectedConfig?.profile ?? '';

  const componentList = (components.data ?? []).filter(
    (c) => c.vehicle_id === selectedVehicleId
  );
  const selectedComponent = resolveSelectedComponent(
    selectedVehicleId,
    selectedComponentId,
    componentList,
  );
  const activeVehicleId = selectedComponent ? selectedVehicleId : null;
  const activeComponentId = selectedComponent ? selectedComponent.id : null;
  const selectedComponentType = selectedComponent?.component_type ?? null;
  const meta = getComponentMeta(selectedComponentType);

  useEffect(() => {
    if (componentList.length === 0) {
      if (selectedComponentId !== null) setSelectedComponentId(null);
      return;
    }
    if (!componentList.some((c) => c.id === selectedComponentId)) {
      setSelectedComponentId(pickDefaultComponent(componentList)?.id ?? null);
    }
  }, [componentList, selectedComponentId]);

  const handleSelectVehicle = (value: string) => {
    const nextVehicleId = value ? Number(value) : null;
    setSelectedVehicleId(nextVehicleId);
    // Clear immediately so no hook ever sees the previous vehicle's component.
    setSelectedComponentId(null);
  };

  const sparklineMetrics = meta.sparklineKeys.map((key, i) => {
    const field = meta.displayFields.find((f) => f.key === key);
    const palette = ['stroke-amber-500', 'stroke-blue-500', 'stroke-emerald-500'];
    return {
      key,
      label: field?.label ?? key,
      unit: field?.unit ?? '',
      color: palette[i % palette.length],
    };
  });

  const telemetry = useSensorReadings(activeVehicleId, activeComponentId, 50);
  const twin = useDigitalTwin(activeVehicleId, activeComponentId);
  const refreshTwin = useRefreshDigitalTwin();

  const sim = useSimulator({
    vehicleId: activeVehicleId,
    componentId: activeComponentId,
    profile,
    scenario,
    intervalMs: speed,
    maxTicks,
    seed: 42,
  });

  const currentLastTick = matchingLastTick(
    sim.lastTick,
    activeVehicleId,
    activeComponentId,
  );

  const handleRefreshTwin = () => {
    if (activeVehicleId === null || activeComponentId === null) return;
    refreshTwin.mutate({ vehicleId: activeVehicleId, componentId: activeComponentId });
  };

  const handleReset = () => {
    sim.reset();
    telemetry.refetch();
    twin.refetch();
  };

  const isLoading = configQuery.isLoading || vehicles.isLoading || components.isLoading;

  if (isLoading) {
    return (
      <div>
        <PageHeader title="Simulator" description="Loading simulator…" />
        <Loading label="Fetching configuration…" />
      </div>
    );
  }

  if (configQuery.isError || vehicles.isError || components.isError) {
    return (
      <div>
        <PageHeader title="Simulator" description="Vehicle-specific brake-pad simulation." />
        <EmptyState title="Failed to load" description="Could not load simulator configuration or fleet data." />
      </div>
    );
  }

  if (mapped.length === 0) {
    return (
      <div>
        <PageHeader title="Simulator" description="Vehicle-specific brake-pad simulation." />
        <EmptyState title="No demo vehicles" description="No configured demo vehicles were found in the backend." />
      </div>
    );
  }

  return (
    <div>
      <PageHeader title="Simulator" description="Generate telemetry for one selected demo vehicle and component at a time." />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-4 space-y-6">
          <Card title="Configuration">
            <div className="space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-500 dark:text-slate-400">Vehicle</label>
                <select
                  value={selectedVehicleId ?? ''}
                  onChange={(e) => handleSelectVehicle(e.target.value)}
                  disabled={sim.isBusy}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
                >
                  {mapped.map((m) => (
                    <option key={m.db.id} value={m.db.id}>
                      {m.config.vehicle_id} ({m.config.profile})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-slate-500 dark:text-slate-400">Component</label>
                <select
                  value={selectedComponentId ?? ''}
                  onChange={(e) => setSelectedComponentId(e.target.value ? Number(e.target.value) : null)}
                  disabled={sim.isBusy || componentList.length === 0}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
                >
                  {componentList.length === 0 && <option value="">No component available</option>}
                  {componentList.map((c) => (
                    <option key={c.id} value={c.id}>{c.component_serial_number ?? `#${c.id}`} · {c.component_type}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-slate-500 dark:text-slate-400">Profile</label>
                <input value={profile} readOnly className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-800" />
              </div>

              <div>
                <label className="text-xs font-medium text-slate-500 dark:text-slate-400">Scenario</label>
                <select
                  value={scenario}
                  onChange={(e) => setScenario(e.target.value)}
                  disabled={sim.isBusy}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
                >
                  {(configQuery.data?.scenarios ?? ['normal', 'accelerated']).map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-slate-500 dark:text-slate-400">Speed</label>
                <select
                  value={speed}
                  onChange={(e) => setSpeed(Number(e.target.value))}
                  disabled={sim.isBusy}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
                >
                  {SPEEDS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-slate-500 dark:text-slate-400">Maximum ticks (0 = unlimited)</label>
                <input
                  type="number"
                  min={0}
                  value={maxTicks}
                  onChange={(e) => setMaxTicks(Math.max(0, Number(e.target.value) || 0))}
                  disabled={sim.isBusy}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
            </div>
          </Card>

          <Card title="Controls">
            <div className="flex flex-wrap gap-2">
              <Button onClick={sim.start} disabled={sim.isBusy || !activeVehicleId || !activeComponentId}>Start</Button>
              <Button variant="secondary" onClick={sim.pause} disabled={sim.state !== 'RUNNING'}>Pause</Button>
              <Button variant="secondary" onClick={sim.resume} disabled={sim.state !== 'PAUSED'}>Resume</Button>
              <Button variant="secondary" onClick={sim.stop} disabled={sim.state !== 'RUNNING' && sim.state !== 'PAUSED'}>Stop</Button>
              <Button variant="ghost" onClick={handleReset} disabled={sim.state === 'RUNNING'}>Reset view</Button>
            </div>
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              Reset clears only the browser session state and chart. It does not delete persisted telemetry or reset the database.
            </p>
            {sim.error && <p className="mt-3 text-sm text-red-600 dark:text-red-400">{sim.error}</p>}
          </Card>
        </div>

        <div className="lg:col-span-8 space-y-6">
          <Card title="Session status">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div>
                <p className="text-xs text-slate-500 dark:text-slate-400">State</p>
                <p className="mt-1 font-medium">{sim.state}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500 dark:text-slate-400">Ticks</p>
                <p className="mt-1 font-medium">{sim.sessionTicks}{maxTicks > 0 ? ` / ${maxTicks}` : ''}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500 dark:text-slate-400">Last tick</p>
                <p className="mt-1 font-medium">{currentLastTick ? parseUtcDate(currentLastTick.timestamp)?.toLocaleTimeString() ?? '—' : '—'}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500 dark:text-slate-400">Profile / scenario</p>
                <p className="mt-1 font-medium">{profile || '—'} / {scenario}</p>
              </div>
            </div>
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              Telemetry is generated one reading per tick and persisted. Downstream analysis remains explicit.
            </p>
          </Card>

          <ComponentTelemetry
            readings={telemetry.data}
            lastTick={currentLastTick}
            componentType={selectedComponentType}
            isLoading={telemetry.isLoading}
            isError={telemetry.isError}
          />
          <Card title="Digital Twin status" description="Latest twin status for the selected component.">
            <div className="mt-1 text-sm font-medium">
              {telemetry.data?.length ?? 0} recent readings · {twin.data && !('error' in twin.data) ? (twin.data as { status: string }).status : 'No twin'}
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {selectedComponentType === 'Brake Pad' ? (
                <Button variant="secondary" size="sm" onClick={handleRefreshTwin} disabled={refreshTwin.isPending || !activeVehicleId || !activeComponentId}>
                  {refreshTwin.isPending ? 'Updating…' : 'Update Digital Twin'}
                </Button>
              ) : (
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Digital Twin updates are currently available for Brake Pad components only.
                  {selectedComponentType ? ` Selected: ${selectedComponentType}.` : ''}
                </p>
              )}
              <Button variant="secondary" size="sm" onClick={() => telemetry.refetch()}>Refresh telemetry</Button>
            </div>
            {refreshTwin.isError && <p className="mt-2 text-sm text-red-600 dark:text-red-400">{refreshTwin.error instanceof Error ? refreshTwin.error.message : 'Twin update failed'}</p>}
            {refreshTwin.isSuccess && <p className="mt-2 text-sm text-emerald-600 dark:text-emerald-400">Digital Twin updated.</p>}
          </Card>

          <Card title={meta.trendLabel} description={`${meta.trendLabel} from persisted telemetry.`}>
            <TelemetryChart
              readings={telemetry.data ?? []}
              valueKey={meta.trendKey}
              label={meta.trendLabel}
              unit={meta.trendUnit}
            />
          </Card>

          <Card title="Telemetry trends" description="Separate scales for each metric.">
            <TelemetrySparklines readings={telemetry.data ?? []} metrics={sparklineMetrics} />
          </Card>

          <Card title="Simulation events" description="Session events for the current simulation.">
            <EventTimeline events={sim.sessionEvents} />
          </Card>

          <ComponentReadingsTable readings={telemetry.data} componentType={selectedComponentType} />

          <Card title="Downstream actions" description="Explicitly run existing SmartFleet modules. No automatic execution occurs.">
            <div className="flex flex-wrap gap-2">
              <a className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800" href={`/predictions?vehicle=${activeVehicleId ?? ''}&component=${activeComponentId ?? ''}`}>Predictions</a>
              <a className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800" href="/maintenance">Maintenance</a>
              <a className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800" href="/costs">Costs</a>
              <a className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800" href="/vendors">Vendors</a>
              <a className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800" href="/procurement">Procurement</a>
              <a className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800" href="/notifications">Notifications</a>
            </div>
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              LSTM requires at least 20 readings. Current persisted readings: {telemetry.data?.length ?? 0}.
            </p>
          </Card>
        </div>
      </div>
    </div>
  );
}