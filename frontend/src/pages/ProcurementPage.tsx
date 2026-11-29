import { useMemo, useState } from 'react';

import { useComponents } from '../hooks/useComponents';
import { useVehicles } from '../hooks/useVehicles';
import {
  useApproveProcurement,
  useCancelProcurement,
  useLatestProcurement,
  useProcurementList,
  useRejectProcurement,
  useRunProcurement,
} from '../hooks/useProcurement';
import type { ProcurementRequest } from '../types/procurement';
import { ProcurementDetailDrawer } from '../components/procurement/ProcurementDetailDrawer';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { Loading } from '../components/ui/Loading';
import { PageHeader } from '../components/ui/PageHeader';
import { formatNumber } from '../utils/formatters';



export default function ProcurementPage() {
  const vehicles = useVehicles();
  const components = useComponents();
  const latest = useLatestProcurement();

  const [vehicleId, setVehicleId] = useState<number | null>(null);
  const [componentId, setComponentId] = useState<number | null>(null);
  const [status, setStatus] = useState('ALL');
  const [search, setSearch] = useState('');

  const list = useProcurementList({ vehicleId, componentId, status, limit: 100 });

  const [detail, setDetail] = useState<ProcurementRequest | null>(null);
  const [action, setAction] = useState<{ req: ProcurementRequest; target: 'APPROVED' | 'REJECTED' | 'CANCELLED' } | null>(null);
  const [reason, setReason] = useState('');
  const [approvedBy, setApprovedBy] = useState('');
  const [actionError, setActionError] = useState<string | null>(null);

  const approve = useApproveProcurement();
  const reject = useRejectProcurement();
  const cancel = useCancelProcurement();
  const runProcurement = useRunProcurement();

  const run = latest.data;

  const filtered = useMemo(() => {
    const rows = list.data?.requests ?? [];
    if (!search.trim()) return rows;
    const q = search.toLowerCase();
    return rows.filter((r) => {
      const hay = `${r.request_id} ${r.vehicle_identifier} ${r.component_serial_number ?? ''} ${r.selected_vendor_name ?? ''}`.toLowerCase();
      return hay.includes(q);
    });
  }, [list.data, search]);

  const handleConfirm = async () => {
    if (!action) return;
    const trimmed = reason.trim();
    if (!trimmed) {
      setActionError('Reason is required.');
      return;
    }
    setActionError(null);
    try {
      if (action.target === 'APPROVED') {
        await approve.mutateAsync({ requestId: action.req.request_id, reason: trimmed, approvedBy: approvedBy.trim() || undefined });
      } else if (action.target === 'REJECTED') {
        await reject.mutateAsync({ requestId: action.req.request_id, reason: trimmed });
      } else {
        await cancel.mutateAsync({ requestId: action.req.request_id, reason: trimmed });
      }
      setAction(null);
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Action failed');
    }
  };

  const handleRun = async () => {
    try {
      await runProcurement.mutateAsync();
    } catch {
      // surfaced via mutation state
    }
  };

  const isLoading = latest.isLoading || list.isLoading;

  if (isLoading) {
    return (
      <div>
        <PageHeader title="Procurement" description="Loading procurement requests…" />
        <Loading label="Fetching procurement data…" />
      </div>
    );
  }

  if (latest.isError || list.isError) {
    return (
      <div>
        <PageHeader title="Procurement" description="Procurement request management." />
        <EmptyState title="Failed to load" description="Could not retrieve procurement data." />
      </div>
    );
  }

  const pendingCount = filtered.filter((r) => r.status === 'PENDING_APPROVAL').length;
  const approvedCount = filtered.filter((r) => r.status === 'APPROVED').length;
  const rejectedCount = filtered.filter((r) => r.status === 'REJECTED').length;
  const cancelledCount = filtered.filter((r) => r.status === 'CANCELLED').length;

  return (
    <div>
      <PageHeader
        title="Procurement"
        description="Procurement requests, approvals, and audit history."
        actions={
          <>
            <button type="button" onClick={() => { latest.refetch(); list.refetch(); }} className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
              Refresh
            </button>
            <button
              type="button"
              onClick={handleRun}
              disabled={runProcurement.isPending}
              className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {runProcurement.isPending ? 'Generating…' : 'Run procurement'}
            </button>
          </>
        }
      />

      <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
        Prototype — procurement requests are simulated proposals. No actual purchase or payment is performed.
      </div>

      {runProcurement.isSuccess && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          Procurement run complete: {runProcurement.data?.summary?.requests_created ?? 0} requests created, {runProcurement.data?.summary?.skipped ?? 0} skipped.
        </div>
      )}
      {runProcurement.isError && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
          {runProcurement.error instanceof Error ? runProcurement.error.message : 'Failed to run procurement'}
        </div>
      )}

      {run && (
        <div className="mb-4 grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6">
          <KpiCard label="Latest run requests" value={run.summary.requests_created} />
          <KpiCard label="Latest run skipped" value={run.summary.skipped} />
          <KpiCard label="Listed requests" value={list.data?.count ?? filtered.length} />
          <KpiCard label="Pending approval" value={pendingCount} tone={pendingCount > 0 ? 'warning' : 'neutral'} />
          <KpiCard label="Approved" value={approvedCount} tone={approvedCount > 0 ? 'success' : 'neutral'} />
          <KpiCard label="Rejected/Cancelled" value={rejectedCount + cancelledCount} />
        </div>
      )}

      <div className="mb-4">
        <Card title="Filters">
          <div className="flex flex-wrap items-center gap-3">
            <select value={vehicleId ?? ''} onChange={(e) => setVehicleId(e.target.value ? Number(e.target.value) : null)} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="">All vehicles</option>
              {(vehicles.data ?? []).map((v) => <option key={v.id} value={v.id}>{v.vehicle_id}</option>)}
            </select>
            <select value={componentId ?? ''} onChange={(e) => setComponentId(e.target.value ? Number(e.target.value) : null)} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="">All components</option>
              {(components.data ?? []).filter((c) => !vehicleId || c.vehicle_id === vehicleId).map((c) => <option key={c.id} value={c.id}>{c.component_serial_number ?? `#${c.id}`}</option>)}
            </select>
            <select value={status} onChange={(e) => setStatus(e.target.value)} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="ALL">All statuses</option>
              <option value="PENDING_APPROVAL">Pending approval</option>
              <option value="APPROVED">Approved</option>
              <option value="REJECTED">Rejected</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search request/vendor/component…"
              className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
            <button type="button" onClick={() => { setVehicleId(null); setComponentId(null); setStatus('ALL'); setSearch(''); }} className="inline-flex h-9 items-center gap-1 rounded-lg border border-slate-200 px-3 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
              Clear
            </button>
          </div>
        </Card>
      </div>

      <div className="mt-6">
        <Card title="Procurement requests" description={`Showing ${filtered.length} of ${list.data?.count ?? 0} (backend limit applies).`}>
          {list.isLoading ? (
            <Loading label="Loading procurement requests…" />
          ) : list.isError ? (
            <EmptyState title="Failed to load" description="Could not retrieve procurement requests." />
          ) : filtered.length === 0 ? (
            <EmptyState title="No procurement requests" description="Run procurement to generate requests." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  <tr>
                    <th className="pb-2">Request</th>
                    <th className="pb-2">Vehicle</th>
                    <th className="pb-2">Component</th>
                    <th className="pb-2">Vendor</th>
                    <th className="pb-2">Priority</th>
                    <th className="pb-2">Qty</th>
                    <th className="pb-2">Unit price</th>
                    <th className="pb-2">Total</th>
                    <th className="pb-2">Delivery</th>
                    <th className="pb-2">Status</th>
                    <th className="pb-2">Stale</th>
                    <th className="pb-2">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {filtered.map((r) => (
                    <tr key={r.request_id}>
                      <td className="py-2 font-medium">{r.request_id}</td>
                      <td className="py-2">{r.vehicle_identifier}</td>
                      <td className="py-2">{r.component_serial_number ?? r.component_id}</td>
                      <td className="py-2">{r.selected_vendor_name ?? '—'}</td>
                      <td className="py-2">{r.maintenance_priority}</td>
                      <td className="py-2">{r.quantity}</td>
                      <td className="py-2">{r.currency} {formatNumber(r.unit_price)}</td>
                      <td className="py-2">{r.currency} {formatNumber(r.total_estimated_cost)}</td>
                      <td className="py-2">{r.estimated_delivery_days ?? '—'} d</td>
                      <td className="py-2">{r.status}</td>
                      <td className="py-2">{r.stale_assessment || r.stale_vendor_recommendation ? 'Yes' : 'No'}</td>
                      <td className="py-2">
                        <div className="flex items-center gap-1">
                          <button type="button" onClick={() => setDetail(r)} className="rounded px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 dark:text-blue-400 dark:hover:bg-blue-950/40">View</button>
                          {r.status === 'PENDING_APPROVAL' && (
                            <>
                              <button type="button" onClick={() => { setActionError(null); setReason(''); setApprovedBy(''); setAction({ req: r, target: 'APPROVED' }); }} className="rounded px-2 py-1 text-xs text-emerald-600 hover:bg-emerald-50 dark:text-emerald-400 dark:hover:bg-emerald-950/40">Approve</button>
                              <button type="button" onClick={() => { setActionError(null); setReason(''); setAction({ req: r, target: 'REJECTED' }); }} className="rounded px-2 py-1 text-xs text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40">Reject</button>
                              <button type="button" onClick={() => { setActionError(null); setReason(''); setAction({ req: r, target: 'CANCELLED' }); }} className="rounded px-2 py-1 text-xs text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800">Cancel</button>
                            </>
                          )}
                          {r.status === 'APPROVED' && (
                            <button type="button" onClick={() => { setActionError(null); setReason(''); setAction({ req: r, target: 'CANCELLED' }); }} className="rounded px-2 py-1 text-xs text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40">Cancel</button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {run && run.skipped.length > 0 && (
        <div className="mt-6">
          <Card title="Skipped components" description="Components not converted into procurement requests.">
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
                  {run.skipped.map((s, i) => (
                    <tr key={i}>
                      <td className="py-2 font-medium">{s.vehicle_identifier}</td>
                      <td className="py-2">{s.component_id}</td>
                      <td className="py-2">{s.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      <ProcurementDetailDrawer rec={detail} onClose={() => setDetail(null)} />

      {action && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setAction(null)} aria-hidden="true" />
          <div className="relative w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-base font-semibold text-slate-900 dark:text-white">Confirm {action.target.toLowerCase()}</h3>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              {action.req.vehicle_identifier} · {action.req.component_serial_number ?? action.req.component_id}
            </p>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Change status from <strong>{action.req.status}</strong> to <strong>{action.target}</strong>?
            </p>
            <div className="mt-3">
              <label className="text-sm font-medium text-slate-700 dark:text-slate-200">Reason (required)</label>
              <textarea
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                rows={3}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
            </div>
            {action.target === 'APPROVED' && (
              <div className="mt-3">
                <label className="text-sm font-medium text-slate-700 dark:text-slate-200">Approved by (optional)</label>
                <input
                  value={approvedBy}
                  onChange={(e) => setApprovedBy(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
            )}
            {actionError && <p className="mt-3 text-sm text-red-600 dark:text-red-400">{actionError}</p>}
            <div className="mt-5 flex justify-end gap-2">
              <button type="button" onClick={() => setAction(null)} disabled={approve.isPending || reject.isPending || cancel.isPending} className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirm}
                disabled={approve.isPending || reject.isPending || cancel.isPending || !reason.trim()}
                className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {approve.isPending || reject.isPending || cancel.isPending ? 'Updating…' : `Confirm ${action.target}`}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function KpiCard({ label, value, tone }: { label: string; value: string | number; tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info' }) {
  const toneClass = tone === 'success' ? 'text-emerald-600 dark:text-emerald-400' : tone === 'warning' ? 'text-amber-600 dark:text-amber-400' : tone === 'danger' ? 'text-red-600 dark:text-red-400' : tone === 'info' ? 'text-blue-600 dark:text-blue-400' : 'text-slate-900 dark:text-white';
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">{label}</p>
      <p className={`mt-2 text-2xl font-semibold tracking-tight ${toneClass}`}>{value}</p>
    </div>
  );
}
