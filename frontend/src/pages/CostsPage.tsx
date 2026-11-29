import { useState } from 'react';

import { useVehicles } from '../hooks/useVehicles';
import { useLatestCostForecast, useRunCostForecast } from '../hooks/useCostForecast';
import { fetchVehicleCostForecast } from '../api/costForecast';
import type { CostEvent, CostForecastRun } from '../types/costForecast';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { Loading } from '../components/ui/Loading';
import { PageHeader } from '../components/ui/PageHeader';
import { formatNumber, parseUtcDate } from '../utils/formatters';

const SCENARIOS = ['optimistic', 'expected', 'conservative'] as const;

export default function CostsPage() {
  const vehicles = useVehicles();

  const [scenario, setScenario] = useState<'optimistic' | 'expected' | 'conservative'>('expected');
  const [horizons, setHorizons] = useState<number[]>([30, 60, 90]);
  const [selectedVehicleId, setSelectedVehicleId] = useState<number | null>(null);
  const [vehicleForecast, setVehicleForecast] = useState<{ events: CostEvent[] } | null>(null);
  const [vehicleLoading, setVehicleLoading] = useState(false);
  const [vehicleError, setVehicleError] = useState<string | null>(null);

  const latest = useLatestCostForecast(scenario);
  const runForecast = useRunCostForecast();

  const data = latest.data as CostForecastRun | undefined;

  const toggleHorizon = (h: number) => {
    setHorizons((prev) => (prev.includes(h) ? prev.filter((x) => x !== h) : [...prev, h].sort()));
  };

  const handleRun = async () => {
    if (horizons.length === 0) return;
    try {
      await runForecast.mutateAsync({ scenario, horizons, staleSeconds: 600, graceSeconds: 120 });
    } catch {
      // error surfaced via mutation state
    }
  };

  const handleVehicleDrill = async (vehicleId: number) => {
    setSelectedVehicleId(vehicleId);
    setVehicleLoading(true);
    setVehicleError(null);
    try {
      const res = await fetchVehicleCostForecast(vehicleId, scenario, 90);
      setVehicleForecast({ events: res.events });
    } catch (e) {
      setVehicleError(e instanceof Error ? e.message : 'Failed to load vehicle forecast');
      setVehicleForecast(null);
    } finally {
      setVehicleLoading(false);
    }
  };

  const clearDrill = () => {
    setSelectedVehicleId(null);
    setVehicleForecast(null);
    setVehicleError(null);
  };

  const isLoading = latest.isLoading;
  const isError = latest.isError;

  if (isLoading) {
    return (
      <div>
        <PageHeader title="Costs" description="Loading cost forecast…" />
        <Loading label="Fetching cost forecast…" />
      </div>
    );
  }

  if (isError) {
    return (
      <div>
        <PageHeader title="Costs" description="Predictive maintenance cost forecasting." />
        <EmptyState title="Failed to load" description="Could not retrieve cost forecast." />
      </div>
    );
  }

  const hasData = !!data && (data.events?.length ?? 0) >= 0 && data.run_id;

  return (
    <div>
      <PageHeader
        title="Costs"
        description="Cumulative maintenance cost projections over 30, 60 and 90 days."
        actions={
          <>
            <button
              type="button"
              onClick={() => latest.refetch()}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              Refresh
            </button>
            <button
              type="button"
              onClick={handleRun}
              disabled={runForecast.isPending || horizons.length === 0}
              className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {runForecast.isPending ? 'Generating…' : 'Run cost forecast'}
            </button>
          </>
        }
      />

      {runForecast.isSuccess && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          Cost forecast generated: {runForecast.data?.events?.length ?? 0} events.
        </div>
      )}
      {runForecast.isError && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
          {runForecast.error instanceof Error ? runForecast.error.message : 'Failed to run cost forecast'}
        </div>
      )}

      {/* Controls */}
      <Card title="Forecast controls" description="Select scenario and horizons, then run. No automatic generation.">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-500 dark:text-slate-400">Scenario:</span>
            {SCENARIOS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setScenario(s)}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium capitalize ${
                  scenario === s
                    ? 'bg-blue-600 text-white'
                    : 'border border-slate-200 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800'
                }`}
              >
                {s}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-500 dark:text-slate-400">Horizons:</span>
            {[30, 60, 90].map((h) => (
              <label key={h} className="flex items-center gap-1 text-sm">
                <input
                  type="checkbox"
                  checked={horizons.includes(h)}
                  onChange={() => toggleHorizon(h)}
                  className="h-4 w-4 rounded border-slate-300"
                />
                {h}d
              </label>
            ))}
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
          Scenario definitions: Optimistic = URGENT only (minimum). Expected = all actionable. Conservative = expected + verification inspections + contingency.
        </p>
      </Card>

      {!hasData ? (
        <div className="mt-6">
          <EmptyState title="No cost forecast" description="Run a cost forecast to see projections." />
        </div>
      ) : (
        <>
          {/* KPIs */}
          <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard label="30-day cumulative" value={`${data.currency} ${formatNumber(data.budget_30_day)}`} />
            <KpiCard label="60-day cumulative" value={`${data.currency} ${formatNumber(data.budget_60_day)}`} />
            <KpiCard label="90-day cumulative" value={`${data.currency} ${formatNumber(data.budget_90_day)}`} />
            <KpiCard label="Total estimated" value={`${data.currency} ${formatNumber(data.total_estimated_cost)}`} />
            <KpiCard label="Base cost" value={`${data.currency} ${formatNumber(data.base_estimated_cost)}`} />
            <KpiCard label="Contingency" value={`${data.currency} ${formatNumber(data.contingency_amount)}`} />
            <KpiCard label="Vehicles affected" value={data.horizon_summaries?.['90']?.vehicles_affected ?? '—'} />
            <KpiCard label="Generated" value={parseUtcDate(data.generated_at)?.toLocaleString() ?? '—'} />
          </div>

          {/* Cumulative horizon chart */}
          <div className="mt-6">
            <Card title="Cumulative cost projection" description={`Scenario: ${data.scenario}. Values are cumulative (30 ⊂ 60 ⊂ 90).`}>
              <div className="space-y-3">
                {[30, 60, 90].map((h) => {
                  const val = h === 30 ? data.budget_30_day : h === 60 ? data.budget_60_day : data.budget_90_day;
                  const max = Math.max(data.budget_90_day, 1);
                  const pct = (val / max) * 100;
                  return (
                    <div key={h} className="flex items-center gap-3">
                      <span className="w-12 text-sm text-slate-500 dark:text-slate-400">{h}d</span>
                      <div className="h-4 flex-1 rounded-full bg-slate-100 dark:bg-slate-800">
                        <div className="h-4 rounded-full bg-blue-500" style={{ width: `${pct}%` }} />
                      </div>
                      <span className="w-24 text-right text-sm font-medium">{data.currency} {formatNumber(val)}</span>
                    </div>
                  );
                })}
              </div>
            </Card>
          </div>

          {/* Breakdowns */}
          <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card title="Cost by component type" description={`Horizon 90 days (${data.currency}).`}>
              <BreakdownTable data={data.horizon_summaries?.['90']?.cost_by_component_type ?? {}} currency={data.currency} />
            </Card>
            <Card title="Cost by priority" description={`Horizon 90 days (${data.currency}).`}>
              <BreakdownTable data={data.horizon_summaries?.['90']?.cost_by_priority ?? {}} currency={data.currency} />
            </Card>
          </div>

          {/* Top contributors */}
          <div className="mt-6">
            <Card title="Top contributors" description="Highest-cost components in the 90-day horizon.">
              {(data.horizon_summaries?.['90']?.top_contributors?.length ?? 0) === 0 ? (
                <EmptyState title="No contributors" description="No forecasted events in this horizon." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      <tr>
                        <th className="pb-2">Vehicle</th>
                        <th className="pb-2">Component</th>
                        <th className="pb-2">Type</th>
                        <th className="pb-2">Priority</th>
                        <th className="pb-2">Event</th>
                        <th className="pb-2">Cost</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {data.horizon_summaries['90'].top_contributors.map((c, i) => (
                        <tr key={i}>
                          <td className="py-2 font-medium">{c.vehicle_identifier ?? '—'}</td>
                          <td className="py-2">{c.component_serial_number ?? '—'}</td>
                          <td className="py-2">{c.component_type ?? '—'}</td>
                          <td className="py-2">{c.maintenance_priority}</td>
                          <td className="py-2">{c.forecast_event}</td>
                          <td className="py-2">{data.currency} {formatNumber(c.estimated_cost)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          </div>

          {/* Events table */}
          <div className="mt-6">
            <Card title="Forecast events" description={`${data.events.length} events (including beyond-horizon).`}>
              {data.events.length === 0 ? (
                <EmptyState title="No events" description="No forecasted maintenance events." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      <tr>
                        <th className="pb-2">Vehicle</th>
                        <th className="pb-2">Component</th>
                        <th className="pb-2">Priority</th>
                        <th className="pb-2">Event</th>
                        <th className="pb-2">Cost</th>
                        <th className="pb-2">Within (days)</th>
                        <th className="pb-2">Horizons</th>
                        <th className="pb-2">Stale</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {data.events.map((e, i) => (
                        <tr key={i}>
                          <td className="py-2 font-medium">{e.vehicle_identifier ?? '—'}</td>
                          <td className="py-2">{e.component_serial_number ?? e.component_id}</td>
                          <td className="py-2">{e.maintenance_priority}</td>
                          <td className="py-2">{e.forecast_event}</td>
                          <td className="py-2">{data.currency} {formatNumber(e.estimated_cost)}</td>
                          <td className="py-2">{e.expected_within_days}</td>
                          <td className="py-2">{e.beyond_horizon ? 'Beyond 90' : e.horizons.join(', ')}</td>
                          <td className="py-2">{e.stale_assessment ? 'Yes' : 'No'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                    Expand details in the table below for reasoning and assumptions.
                  </p>
                </div>
              )}
            </Card>
          </div>

          {/* Event details */}
          <div className="mt-6">
            <Card title="Event details" description="Reasoning and assumptions per forecasted event.">
              <div className="space-y-3">
                {data.events.map((e, i) => (
                  <details key={i} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                    <summary className="cursor-pointer text-sm font-medium">
                      {e.vehicle_identifier ?? '—'} · {e.component_serial_number ?? e.component_id} · {e.forecast_event} · {data.currency} {formatNumber(e.estimated_cost)}
                    </summary>
                    <div className="mt-2 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                      <p>{e.reasoning}</p>
                      <p>Health: {e.health_status ?? '—'} · RUL: {e.predicted_rul_days ?? '—'} · Failure prob: {e.failure_probability ?? '—'} · Risk: {e.risk_level ?? '—'}</p>
                      <p>Confidence: {e.confidence ?? '—'} · Recommendation status: {e.recommendation_status ?? '—'}</p>
                      <p>Cost assumption notes: {e.cost_assumption_notes ?? '—'}</p>
                    </div>
                  </details>
                ))}
              </div>
            </Card>
          </div>

          {/* Skipped */}
          <div className="mt-6">
            <Card title="Skipped components" description="Components not included in this forecast.">
              {data.skipped.length === 0 ? (
                <EmptyState title="No skipped components" description="All registered components were evaluated." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      <tr>
                        <th className="pb-2">Vehicle</th>
                        <th className="pb-2">Component</th>
                        <th className="pb-2">Type</th>
                        <th className="pb-2">Reason</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {data.skipped.map((s, i) => (
                        <tr key={i}>
                          <td className="py-2 font-medium">{s.vehicle_identifier}</td>
                          <td className="py-2">{s.component_id}</td>
                          <td className="py-2">{s.component_type}</td>
                          <td className="py-2">{s.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          </div>

          {/* Assumptions and limitations */}
          <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card title="Assumptions" description="Backend-provided forecast assumptions.">
              <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600 dark:text-slate-300">
                {data.assumptions.map((a, i) => <li key={i}>{a}</li>)}
              </ul>
              <p className="mt-3 text-xs font-medium text-amber-600 dark:text-amber-400">
                Prototype estimates — not actual vendor quotations or guaranteed costs.
              </p>
            </Card>
            <Card title="Limitations" description="Backend-provided limitations.">
              <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600 dark:text-slate-300">
                {data.limitations.map((l, i) => <li key={i}>{l}</li>)}
              </ul>
            </Card>
          </div>

          <div className="mt-6">
            <Card title="Cost assumptions snapshot" description="Configured prototype cost assumptions.">
              <pre className="overflow-x-auto rounded-lg bg-slate-100 p-3 text-xs dark:bg-slate-800">
                {JSON.stringify(data.cost_assumptions, null, 2)}
              </pre>
            </Card>
          </div>

          {/* Vehicle drill-down */}
          <div className="mt-6">
            <Card title="Vehicle drill-down" description="Fetch forecast details for a selected vehicle.">
              <div className="flex flex-wrap items-center gap-3">
                <select
                  value={selectedVehicleId ?? ''}
                  onChange={(e) => {
                    const v = e.target.value ? Number(e.target.value) : null;
                    setSelectedVehicleId(v);
                    setVehicleForecast(null);
                    setVehicleError(null);
                    if (v) handleVehicleDrill(v);
                  }}
                  className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
                >
                  <option value="">Select vehicle…</option>
                  {(vehicles.data ?? []).map((v) => <option key={v.id} value={v.id}>{v.vehicle_id}</option>)}
                </select>
                {selectedVehicleId && (
                  <button type="button" onClick={clearDrill} className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
                    Clear
                  </button>
                )}
              </div>
              {vehicleLoading && <Loading className="mt-3" label="Loading vehicle forecast…" />}
              {vehicleError && <p className="mt-3 text-sm text-red-600 dark:text-red-400">{vehicleError}</p>}
              {vehicleForecast && (
                <div className="mt-3">
                  <p className="mb-2 text-sm font-medium">{vehicleForecast.events.length} events</p>
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                        <tr>
                          <th className="pb-2">Component</th>
                          <th className="pb-2">Priority</th>
                          <th className="pb-2">Event</th>
                          <th className="pb-2">Cost</th>
                          <th className="pb-2">Within</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                        {vehicleForecast.events.map((e, i) => (
                          <tr key={i}>
                            <td className="py-2">{e.component_serial_number ?? e.component_id}</td>
                            <td className="py-2">{e.maintenance_priority}</td>
                            <td className="py-2">{e.forecast_event}</td>
                            <td className="py-2">{data.currency} {formatNumber(e.estimated_cost)}</td>
                            <td className="py-2">{e.expected_within_days}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}

function KpiCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">{label}</p>
      <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">{value}</p>
    </div>
  );
}

function BreakdownTable({ data, currency }: { data: Record<string, number>; currency: string }) {
  const entries = Object.entries(data);
  if (entries.length === 0) {
    return <p className="text-sm text-slate-500 dark:text-slate-400">No data.</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
          <tr>
            <th className="pb-2">Key</th>
            <th className="pb-2 text-right">Cost</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
          {entries.map(([k, v]) => (
            <tr key={k}>
              <td className="py-2">{k}</td>
              <td className="py-2 text-right">{currency} {formatNumber(v)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}