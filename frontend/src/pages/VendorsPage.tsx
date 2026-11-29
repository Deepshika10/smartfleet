import { useMemo, useState } from 'react';

import { X } from 'lucide-react';
import { useComponents } from '../hooks/useComponents';
import { useVehicles } from '../hooks/useVehicles';
import { useLatestVendorOptimization, useRunVendorOptimization, useVendorRecommendations } from '../hooks/useVendorOptimization';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { Loading } from '../components/ui/Loading';
import { PageHeader } from '../components/ui/PageHeader';
import { StatusBadge } from '../components/ui/StatusBadge';
import { formatNumber, parseUtcDate } from '../utils/formatters';
import type { VendorRecommendation } from '../types/vendor';

export default function VendorsPage() {
  const vehicles = useVehicles();
  const components = useComponents();
  const latest = useLatestVendorOptimization();
  const runOpt = useRunVendorOptimization();

  const [vehicleId, setVehicleId] = useState<number | null>(null);
  const [componentId, setComponentId] = useState<number | null>(null);
  const [vendorFilter, setVendorFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('ALL');
  const [availabilityFilter, setAvailabilityFilter] = useState('ALL');
  const [selected, setSelected] = useState<VendorRecommendation | null>(null);
  const [history, setHistory] = useState(false);


  const data = latest.data;
  const recs = useMemo(() => data?.recommendations ?? [], [data]);

  const filtered = useMemo(() => {
    return recs.filter((r) => {
      if (vehicleId && r.vehicle_id !== vehicleId) return false;
      if (componentId && r.component_id !== componentId) return false;
      if (priorityFilter !== 'ALL' && r.maintenance_priority !== priorityFilter) return false;
      if (vendorFilter.trim()) {
        const q = vendorFilter.toLowerCase();
        const hay = `${r.best_vendor?.vendor_name ?? ''} ${r.best_vendor?.vendor_id ?? ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (availabilityFilter === 'available' && !r.best_vendor) return false;
      if (availabilityFilter === 'none' && r.best_vendor) return false;
      return true;
    });
  }, [recs, vehicleId, componentId, priorityFilter, vendorFilter, availabilityFilter]);

  const clearFilters = () => {
    setVehicleId(null);
    setComponentId(null);
    setVendorFilter('');
    setPriorityFilter('ALL');
    setAvailabilityFilter('ALL');
  };

  const handleRun = async () => {
    try {
      await runOpt.mutateAsync();
    } catch {
      // surfaced via mutation state
    }
  };

  if (latest.isLoading) {
    return (
      <div>
        <PageHeader title="Vendors" description="Loading vendor optimization…" />
        <Loading label="Fetching vendor recommendations…" />
      </div>
    );
  }

  if (latest.isError) {
    return (
      <div>
        <PageHeader title="Vendors" description="Vendor optimization and ranking." />
        <EmptyState title="Failed to load" description="Could not retrieve vendor optimization results." />
      </div>
    );
  }

  const hasData = !!data && (data.recommendations?.length ?? 0) > 0;

  return (
    <div>
      <PageHeader
        title="Vendors"
        description="Ranked vendor recommendations for maintenance requirements."
        actions={
          <>
            <button type="button" onClick={() => latest.refetch()} className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
              Refresh
            </button>
            <button
              type="button"
              onClick={handleRun}
              disabled={runOpt.isPending}
              className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {runOpt.isPending ? 'Optimizing…' : 'Run vendor optimization'}
            </button>
          </>
        }
      />

      <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
        Prototype — vendor information is simulated and is not connected to real suppliers or live inventory.
      </div>

      {runOpt.isSuccess && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          Vendor optimization complete: {runOpt.data?.summary?.vendors_recommended ?? 0} components with vendors.
        </div>
      )}
      {runOpt.isError && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
          {runOpt.error instanceof Error ? runOpt.error.message : 'Failed to run vendor optimization'}
        </div>
      )}

      {data && (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          <KpiCard label="Components processed" value={data.summary.components_processed} />
          <KpiCard label="Vendors recommended" value={data.summary.vendors_recommended} />
          <KpiCard label="No eligible vendor" value={data.summary.no_eligible_vendor} />
          <KpiCard label="Skipped" value={data.summary.skipped} />
          <KpiCard label="Vendor issues" value={data.summary.vendor_issues} />
        </div>
      )}

      <div className="mt-6">
        <Card title="Filters">
          <div className="flex flex-wrap items-center gap-3">
            <select value={vehicleId ?? ''} onChange={(e) => setVehicleId(e.target.value ? Number(e.target.value) : null)} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="">All vehicles</option>
              {(vehicles.data ?? []).map((v) => <option key={v.id} value={v.id}>{v.vehicle_id}</option>)}
            </select>
            <select value={componentId ?? ''} onChange={(e) => setComponentId(e.target.value ? Number(e.target.value) : null)} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="">All components</option>
              {(components.data ?? []).filter((c: { id: number; vehicle_id: number }) => !vehicleId || c.vehicle_id === vehicleId).map((c) => <option key={c.id} value={c.id}>{c.component_serial_number ?? `#${c.id}`}</option>)}
            </select>
            <select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="ALL">All priorities</option>
              {['URGENT', 'HIGH', 'MEDIUM', 'LOW', 'MONITOR'].map((p) => <option key={p} value={p}>{p}</option>)}
            </select>
            <select value={availabilityFilter} onChange={(e) => setAvailabilityFilter(e.target.value)} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="ALL">All availability</option>
              <option value="available">Has vendor</option>
              <option value="none">No vendor</option>
            </select>
            <input
              value={vendorFilter}
              onChange={(e) => setVendorFilter(e.target.value)}
              placeholder="Search vendor…"
              className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
            <button type="button" onClick={clearFilters} className="inline-flex h-9 items-center gap-1 rounded-lg border border-slate-200 px-3 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
              Clear
            </button>
          </div>
        </Card>
      </div>

      <div className="mt-6">
        <Card title="Vendor recommendations" description={data ? `Run ${data.run_id} · ${filtered.length} of ${recs.length} shown` : 'No optimization run yet.'}>
          {!hasData ? (
            <EmptyState title="No vendor optimization run" description="Run vendor optimization to generate vendor recommendations." />
          ) : filtered.length === 0 ? (
            <EmptyState title="No matching recommendations" description="Adjust filters or run optimization." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  <tr>
                    <th className="pb-2">Vehicle</th>
                    <th className="pb-2">Component</th>
                    <th className="pb-2">Priority</th>
                    <th className="pb-2">Best vendor</th>
                    <th className="pb-2">Score</th>
                    <th className="pb-2">Price</th>
                    <th className="pb-2">Stock</th>
                    <th className="pb-2">Lead (d)</th>
                    <th className="pb-2">Rating</th>
                    <th className="pb-2">Warranty (mo)</th>
                    <th className="pb-2">Stale</th>
                    <th className="pb-2">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {filtered.map((r) => (
                    <tr key={r.vendor_recommendation_id}>
                      <td className="py-2 font-medium">{r.vehicle_identifier}</td>
                      <td className="py-2">{r.component_serial_number ?? r.component_id}</td>
                      <td className="py-2"><StatusBadge label={r.maintenance_priority} tone={r.maintenance_priority === 'URGENT' ? 'danger' : r.maintenance_priority === 'HIGH' ? 'warning' : r.maintenance_priority === 'MEDIUM' ? 'info' : 'success'} /></td>
                      <td className="py-2">{r.best_vendor?.vendor_name ?? '—'}</td>
                      <td className="py-2">{r.best_vendor ? r.best_vendor.score.toFixed(4) : '—'}</td>
                      <td className="py-2">{r.best_vendor ? `${data?.currency ?? 'INR'} ${formatNumber(r.best_vendor.price)}` : '—'}</td>
                      <td className="py-2">{r.best_vendor?.stock_quantity ?? '—'}</td>
                      <td className="py-2">{r.best_vendor?.lead_time_days ?? '—'}</td>
                      <td className="py-2">{r.best_vendor ? formatNumber(r.best_vendor.rating, 1) : '—'}</td>
                      <td className="py-2">{r.best_vendor?.warranty_months ?? '—'}</td>
                      <td className="py-2">{r.stale_assessment ? 'Yes' : 'No'}</td>
                      <td className="py-2">
                        <button type="button" onClick={() => { setSelected(r); setHistory(false); }} className="rounded px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 dark:text-blue-400 dark:hover:bg-blue-950/40">
                          Details
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {selected && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setSelected(null)} aria-hidden="true" />
          <div className="relative h-full w-full max-w-3xl overflow-y-auto bg-white p-6 shadow-xl dark:bg-slate-900">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Vendor optimization details</h2>
              <button type="button" onClick={() => setSelected(null)} className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-4 space-y-1 text-sm">
              <p><span className="font-medium">Vehicle:</span> {selected.vehicle_identifier}</p>
              <p><span className="font-medium">Component:</span> {selected.component_serial_number ?? selected.component_id}</p>
              <p><span className="font-medium">Type:</span> {selected.component_type ?? '—'}</p>
              <p><span className="font-medium">Priority:</span> {selected.maintenance_priority}</p>
              <p><span className="font-medium">Confidence:</span> {selected.confidence ?? '—'}</p>
              <p><span className="font-medium">Stale:</span> {selected.stale_assessment ? 'Yes' : 'No'}</p>
              <p><span className="font-medium">Status:</span> {selected.status}</p>
            </div>

            <div className="mt-4">
              <h3 className="mb-2 text-sm font-semibold">Ranked vendors</h3>
              {selected.ranked_vendors.length === 0 ? (
                <p className="text-sm text-slate-500 dark:text-slate-400">No ranked vendors.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      <tr>
                        <th className="pb-2">Rank</th>
                        <th className="pb-2">Vendor</th>
                        <th className="pb-2">Score</th>
                        <th className="pb-2">Price</th>
                        <th className="pb-2">Stock</th>
                        <th className="pb-2">Lead</th>
                        <th className="pb-2">Rating</th>
                        <th className="pb-2">Warranty</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {selected.ranked_vendors.map((v) => (
                        <tr key={v.vendor_id} className={v.vendor_id === selected.best_vendor?.vendor_id ? 'bg-blue-50 dark:bg-blue-950/30' : ''}>
                          <td className="py-2">{v.rank ?? '—'}</td>
                          <td className="py-2 font-medium">{v.vendor_name}</td>
                          <td className="py-2">{v.score.toFixed(4)}</td>
                          <td className="py-2">{data?.currency ?? 'INR'} {formatNumber(v.price)}</td>
                          <td className="py-2">{v.stock_quantity}</td>
                          <td className="py-2">{v.lead_time_days}d</td>
                          <td className="py-2">{formatNumber(v.rating, 1)}</td>
                          <td className="py-2">{v.warranty_months}mo</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {selected.score_breakdown && (
              <div className="mt-4">
                <h3 className="mb-2 text-sm font-semibold">Score breakdown (best vendor)</h3>
                <div className="space-y-2 text-sm">
                  {Object.entries(selected.score_breakdown.weights).map(([k, w]) => {
                    const ns = selected.score_breakdown!.normalized_scores[k];
                    const wc = selected.score_breakdown!.weighted_contributions[k];
                    return (
                      <div key={k} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 dark:border-slate-800">
                        <span className="capitalize">{k}</span>
                        <span className="text-xs text-slate-500 dark:text-slate-400">
                          weight {w} · normalized {ns.toFixed(4)} · contribution {wc.toFixed(4)}
                        </span>
                      </div>
                    );
                  })}
                </div>
                <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                  Weights vary by maintenance urgency. Scores are normalized 0–1.
                </p>
              </div>
            )}

            <div className="mt-4">
              <h3 className="mb-2 text-sm font-semibold">Reasoning</h3>
              <p className="text-sm text-slate-600 dark:text-slate-300">{selected.reasoning}</p>
            </div>

            {selected.evidence.length > 0 && (
              <div className="mt-4">
                <h3 className="mb-2 text-sm font-semibold">Evidence</h3>
                <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600 dark:text-slate-300">
                  {selected.evidence.map((e, i) => <li key={i}>{e}</li>)}
                </ul>
              </div>
            )}

            <div className="mt-4">
              <button
                type="button"
                onClick={() => setHistory((h) => !h)}
                className="text-sm text-blue-600 hover:underline dark:text-blue-400"
              >
                {history ? 'Hide history' : 'Show history for this component'}
              </button>
              {history && (
                <VendorHistory vehicleId={selected.vehicle_id} componentId={selected.component_id} />
              )}
            </div>
          </div>
        </div>
      )}

      <div className="mt-6">
        <Card title="Skipped components" description="Components without an eligible vendor recommendation.">
          {!data || data.skipped.length === 0 ? (
            <EmptyState title="No skipped components" description="All processed components had vendor recommendations." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  <tr>
                    <th className="pb-2">Vehicle</th>
                    <th className="pb-2">Component</th>
                    <th className="pb-2">Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {data.skipped.map((s, i) => (
                    <tr key={i}>
                      <td className="py-2 font-medium">{s.vehicle_identifier}</td>
                      <td className="py-2">{s.component_id}</td>
                      <td className="py-2">{s.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      <div className="mt-6">
        <Card title="Vendor issues" description="Invalid or ineligible vendor data.">
          {!data || data.vendor_issues.length === 0 ? (
            <EmptyState title="No vendor issues" description="No invalid vendor data detected." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  <tr>
                    <th className="pb-2">Vehicle</th>
                    <th className="pb-2">Component</th>
                    <th className="pb-2">Vendor</th>
                    <th className="pb-2">Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {data.vendor_issues.map((v, i) => (
                    <tr key={i}>
                      <td className="py-2 font-medium">{v.vehicle_id}</td>
                      <td className="py-2">{v.component_id}</td>
                      <td className="py-2">{v.vendor_id ?? '—'}</td>
                      <td className="py-2">{v.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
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

function VendorHistory({ vehicleId, componentId }: { vehicleId: number; componentId: number }) {
  const { data, isLoading, isError } = useVendorRecommendations(vehicleId, componentId, true);
  if (isLoading) return <p className="mt-2 text-sm text-slate-500">Loading history…</p>;
  if (isError) return <p className="mt-2 text-sm text-red-600">Failed to load history.</p>;
  const items = data?.recommendations ?? [];
  if (items.length === 0) return <p className="mt-2 text-sm text-slate-500">No history.</p>;
  return (
    <div className="mt-3 space-y-2">
      {items.map((r) => (
        <div key={r.vendor_recommendation_id} className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
          <div className="flex items-center justify-between">
            <span className="font-medium">{r.best_vendor?.vendor_name ?? 'No vendor'}</span>
            <span className="text-xs text-slate-500 dark:text-slate-400">{parseUtcDate(r.created_at)?.toLocaleString() ?? '—'}</span>
          </div>
          <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Score {r.best_vendor?.score?.toFixed(4) ?? '—'} · {r.status}
          </div>
        </div>
      ))}
    </div>
  );
}