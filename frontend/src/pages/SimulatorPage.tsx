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
import { DegradationChart } from '../components/simulator/DegradationChart';
import { EventTimeline } from '../components/simulator/EventTimeline';
import { TelemetrySparklines } from '../components/simulator/TelemetrySparklines';
import { formatDate, formatNumber, parseUtcDate } from '../utils/formatters';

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
    (c) => c.vehicle_id === selectedVehicleId && c.component_type === 'Brake Pad'
  );

  useEffect(() => {
    if (selectedComponentId === null && componentList.length > 0) {
      setSelectedComponentId(componentList[0].id);
    }
    if (selectedComponentId !== null && !componentList.some((c) => c.id === selectedComponentId)) {
      setSelectedComponentId(componentList[0]?.id ?? null);
    }
  }, [componentList, selectedComponentId]);

  const telemetry = useSensorReadings(selectedVehicleId, selectedComponentId, 50);
  const twin = useDigitalTwin(selectedVehicleId, selectedComponentId);
  const refreshTwin = useRefreshDigitalTwin();

  const sim = useSimulator({
    vehicleId: selectedVehicleId,
    componentId: selectedComponentId,
    profile,
    scenario,
    intervalMs: speed,
    maxTicks,
    seed: 42,
  });

  const readings = telemetry.data ?? [];
  const latestReading = readings.length > 0 ? readings[readings.length - 1] : null;
  const displayReading = sim.lastTick
    ? {
        temperature: sim.lastTick.temperature,
        thickness: sim.lastTick.thickness,
        braking_frequency: sim.lastTick.braking_frequency,
        mileage: sim.lastTick.mileage,
        timestamp: sim.lastTick.timestamp,
      }
    : latestReading;

  const handleRefreshTwin = () => {
    if (selectedVehicleId === null || selectedComponentId === null) return;
    refreshTwin.mutate({ vehicleId: selectedVehicleId, componentId: selectedComponentId });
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
      <PageHeader title="Simulator" description="Generate brake-pad telemetry for one selected demo vehicle at a time." />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-4 space-y-6">
          <Card title="Configuration">
            <div className="space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-500 dark:text-slate-400">Vehicle</label>
                <select
                  value={selectedVehicleId ?? ''}
                  onChange={(e) => setSelectedVehicleId(e.target.value ? Number(e.target.value) : null)}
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
                  {componentList.length === 0 && <option value="">No Brake Pad component</option>}
                  {componentList.map((c) => (
                    <option key={c.id} value={c.id}>{c.component_serial_number ?? `#${c.id}`}</option>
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
              <Button onClick={sim.start} disabled={sim.isBusy || !selectedVehicleId || !selectedComponentId}>Start</Button>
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
                <p className="mt-1 font-medium">{sim.lastTick ? parseUtcDate(sim.lastTick.timestamp)?.toLocaleTimeString() ?? '—' : '—'}</p>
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

          <Card title="Live telemetry" description="Latest persisted sensor snapshot for the selected component.">
            {telemetry.isLoading ? (
              <Loading label="Loading telemetry…" />
            ) : telemetry.isError ? (
              <EmptyState title="Failed to load telemetry" description="Could not retrieve sensor readings." />
            ) : !displayReading ? (
              <EmptyState title="No telemetry yet" description="Start the simulator or run the batch simulator to generate readings." />
            ) : (
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                <div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Temperature</p>
                  <p className="mt-1 text-lg font-semibold">{formatNumber(displayReading.temperature)} °C</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Thickness</p>
                  <p className="mt-1 text-lg font-semibold">{formatNumber(displayReading.thickness)} mm</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Braking frequency</p>
                  <p className="mt-1 text-lg font-semibold">{formatNumber(displayReading.braking_frequency, 0)}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Mileage</p>
                  <p className="mt-1 text-lg font-semibold">{formatNumber(displayReading.mileage, 0)} km</p>
                </div>
                <div className="sm:col-span-2">
                  <p className="text-xs text-slate-500 dark:text-slate-400">Reading timestamp</p>
                  <p className="mt-1 text-sm font-medium">{formatDate(displayReading.timestamp)}</p>
                </div>
                <div className="sm:col-span-2">
                  <p className="text-xs text-slate-500 dark:text-slate-400">Data status</p>
                  <p className="mt-1 text-sm font-medium">
                    {telemetry.data?.length ?? 0} recent readings · {twin.data && !('error' in twin.data) ? (twin.data as { status: string }).status : 'No twin'} · {telemetry.data && (telemetry.data.length >= 20) ? 'LSTM ready' : 'Need 20 readings'}
                  </p>
                </div>
              </div>
            )}
            <div className="mt-4 flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" onClick={handleRefreshTwin} disabled={refreshTwin.isPending || !selectedVehicleId || !selectedComponentId}>
                {refreshTwin.isPending ? 'Updating…' : 'Update Digital Twin'}
              </Button>
              <Button variant="secondary" size="sm" onClick={() => telemetry.refetch()}>Refresh telemetry</Button>
            </div>
            {refreshTwin.isError && <p className="mt-2 text-sm text-red-600 dark:text-red-400">{refreshTwin.error instanceof Error ? refreshTwin.error.message : 'Twin update failed'}</p>}
            {refreshTwin.isSuccess && <p className="mt-2 text-sm text-emerald-600 dark:text-emerald-400">Digital Twin updated.</p>}
          </Card>

          <Card title="Thickness degradation" description="Brake-pad thickness trend from persisted telemetry.">
            <DegradationChart readings={telemetry.data ?? []} />
          </Card>

          <Card title="Telemetry trends" description="Separate scales for each metric.">
            <TelemetrySparklines readings={telemetry.data ?? []} />
          </Card>

          <Card title="Simulation events" description="Session events for the current simulation.">
            <EventTimeline events={sim.sessionEvents} />
          </Card>

          <Card title="Recent telemetry" description="Latest persisted readings for the selected vehicle/component.">
            {(telemetry.data?.length ?? 0) === 0 ? (
              <EmptyState title="No telemetry" description="No sensor readings are available for this component yet." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                    <tr>
                      <th className="pb-2">Timestamp</th>
                      <th className="pb-2">Temp (°C)</th>
                      <th className="pb-2">Thickness (mm)</th>
                      <th className="pb-2">Braking</th>
                      <th className="pb-2">Mileage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {[...(telemetry.data ?? [])].reverse().map((r) => (
                      <tr key={r.id}>
                        <td className="py-2">{formatDate(r.timestamp)}</td>
                        <td className="py-2">{formatNumber(r.temperature)}</td>
                        <td className="py-2">{formatNumber(r.thickness)}</td>
                        <td className="py-2">{r.braking_frequency}</td>
                        <td className="py-2">{formatNumber(r.mileage, 0)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card title="Downstream actions" description="Explicitly run existing SmartFleet modules. No automatic execution occurs.">
            <div className="flex flex-wrap gap-2">
              <a className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800" href={`/predictions?vehicle=${selectedVehicleId ?? ''}&component=${selectedComponentId ?? ''}`}>Predictions</a>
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