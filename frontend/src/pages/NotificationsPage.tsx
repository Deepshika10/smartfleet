import { useMemo, useState } from 'react';

import { useComponents } from '../hooks/useComponents';
import { useVehicles } from '../hooks/useVehicles';
import {
  useDismissNotification,
  useMarkAcknowledged,
  useMarkRead,
  useNotifications,
  useNotificationSummary,
  useProcessNotifications,
  useResolveNotification,
} from '../hooks/useNotifications';
import type { Notification } from '../types/notification';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { Loading } from '../components/ui/Loading';
import { PageHeader } from '../components/ui/PageHeader';
import { StatusBadge } from '../components/ui/StatusBadge';
import { parseUtcDate } from '../utils/formatters';
import { NotificationDetailDrawer } from '../components/notifications/NotificationDetailDrawer';

const SEVERITY_ORDER = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'INFO'];
const CATEGORIES = ['ALL', 'HEALTH', 'MAINTENANCE', 'VENDOR', 'PROCUREMENT', 'COST', 'DATA'];
const SEVERITIES = ['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'INFO'];

export default function NotificationsPage() {
  const vehicles = useVehicles();
  const components = useComponents();

  const [page, setPage] = useState(0);
  const limit = 50;
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [category, setCategory] = useState('ALL');
  const [severity, setSeverity] = useState('ALL');
  const [vehicleId, setVehicleId] = useState<number | null>(null);
  const [componentId, setComponentId] = useState<number | null>(null);
  const [search, setSearch] = useState('');
  const [groupBy, setGroupBy] = useState<'severity' | 'category' | 'none'>('severity');
  const [scopeVehicle, setScopeVehicle] = useState<number | null>(null);
  const [scopeComponent, setScopeComponent] = useState<number | null>(null);

  const [detail, setDetail] = useState<Notification | null>(null);
  const [action, setAction] = useState<{ n: Notification; type: 'resolve' | 'dismiss' } | null>(null);
  const [reason, setReason] = useState('');
  const [actionError, setActionError] = useState<string | null>(null);

  const params = {
    limit,
    offset: page * limit,
    unreadOnly,
    category,
    severity,
    vehicleId,
    componentId,
  };

  const list = useNotifications(params);
  const summary = useNotificationSummary();
  const process = useProcessNotifications();
  const markRead = useMarkRead();
  const markAck = useMarkAcknowledged();
  const resolve = useResolveNotification();
  const dismiss = useDismissNotification();

  const items = useMemo(() => list.data?.notifications ?? [], [list.data]);
  const total = list.data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / limit));

  const filtered = useMemo(() => {
    if (!search.trim()) return items;
    const q = search.toLowerCase();
    return items.filter((n) => {
      const hay = `${n.title} ${n.message} ${n.category} ${n.severity}`.toLowerCase();
      return hay.includes(q);
    });
  }, [items, search]);

  const grouped = useMemo(() => {
    if (groupBy === 'none') return [{ key: 'All', items: filtered }];
    const map = new Map<string, Notification[]>();
    for (const n of filtered) {
      const key = groupBy === 'severity' ? n.severity : n.category;
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(n);
    }
    const keys = groupBy === 'severity' ? SEVERITY_ORDER : [...map.keys()].sort();
    return keys.filter((k) => map.has(k)).map((k) => ({ key: k, items: map.get(k)! }));
  }, [filtered, groupBy]);

  const handleProcess = async () => {
    try {
      await process.mutateAsync({ vehicleId: scopeVehicle, componentId: scopeComponent });
    } catch {
      // surfaced
    }
  };

  const handleAction = async () => {
    if (!action) return;
    const trimmed = reason.trim();
    if (action.type === 'resolve' && !trimmed) {
      setActionError('Reason is required.');
      return;
    }
    setActionError(null);
    try {
      if (action.type === 'resolve') {
        await resolve.mutateAsync({ id: action.n.notification_id, reason: trimmed });
      } else {
        await dismiss.mutateAsync({ id: action.n.notification_id, reason: trimmed || undefined });
      }
      setAction(null);
      setReason('');
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Action failed');
    }
  };

  const handleRead = async (n: Notification) => {
    try {
      await markRead.mutateAsync(n.notification_id);
    } catch {
      // surfaced via query error? mutation error not shown; ignore
    }
  };

  const handleAck = async (n: Notification) => {
    try {
      await markAck.mutateAsync(n.notification_id);
    } catch {
      // ignore
    }
  };

  const resetPage = () => setPage(0);

  if (list.isLoading && !list.data) {
    return (
      <div>
        <PageHeader title="Notifications" description="Loading notifications…" />
        <Loading label="Fetching notifications…" />
      </div>
    );
  }

  if (list.isError) {
    return (
      <div>
        <PageHeader title="Notifications" description="Notification and alert management." />
        <EmptyState title="Failed to load" description="Could not retrieve notifications." />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Notifications"
        description="Centralized alerts and notification management."
        actions={
          <>
            <select
              value={scopeVehicle ?? ''}
              onChange={(e) => setScopeVehicle(e.target.value ? Number(e.target.value) : null)}
              className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">Fleet scope</option>
              {(vehicles.data ?? []).map((v) => <option key={v.id} value={v.id}>{v.vehicle_id}</option>)}
            </select>
            <select
              value={scopeComponent ?? ''}
              onChange={(e) => setScopeComponent(e.target.value ? Number(e.target.value) : null)}
              className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">All components</option>
              {(components.data ?? []).filter((c) => !scopeVehicle || c.vehicle_id === scopeVehicle).map((c) => <option key={c.id} value={c.id}>{c.component_serial_number ?? `#${c.id}`}</option>)}
            </select>
            <button
              type="button"
              onClick={handleProcess}
              disabled={process.isPending}
              className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {process.isPending ? 'Processing…' : 'Process notifications'}
            </button>
            <button type="button" onClick={() => list.refetch()} className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
              Refresh
            </button>
          </>
        }
      />

      {process.isSuccess && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          Processing {process.data.status}: created {process.data.notifications_created}, duplicates {process.data.duplicates_skipped}, resolved {process.data.notifications_resolved}.
          {process.data.errors.length > 0 && <span className="ml-2 text-red-600 dark:text-red-400">Errors: {process.data.errors.join('; ')}</span>}
        </div>
      )}
      {process.isError && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
          {process.error instanceof Error ? process.error.message : 'Processing failed'}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6">
        <KpiCard label="Total" value={summary.data?.total ?? 0} />
        <KpiCard label="Unread" value={summary.data?.unread ?? 0} tone={(summary.data?.unread ?? 0) > 0 ? 'warning' : 'success'} />
        <KpiCard label="Critical" value={summary.data?.by_severity?.CRITICAL ?? 0} tone="danger" />
        <KpiCard label="High" value={summary.data?.by_severity?.HIGH ?? 0} tone="warning" />
        <KpiCard label="Medium" value={summary.data?.by_severity?.MEDIUM ?? 0} tone="info" />
        <KpiCard label="Low/Info" value={(summary.data?.by_severity?.LOW ?? 0) + (summary.data?.by_severity?.INFO ?? 0)} />
      </div>

      <div className="mt-6">
        <Card title="Filters">
          <div className="flex flex-wrap items-center gap-3">
            <select value={category} onChange={(e) => { setCategory(e.target.value); resetPage(); }} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <select value={severity} onChange={(e) => { setSeverity(e.target.value); resetPage(); }} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              {SEVERITIES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
            <select value={vehicleId ?? ''} onChange={(e) => { setVehicleId(e.target.value ? Number(e.target.value) : null); resetPage(); }} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="">All vehicles</option>
              {(vehicles.data ?? []).map((v) => <option key={v.id} value={v.id}>{v.vehicle_id}</option>)}
            </select>
            <select value={componentId ?? ''} onChange={(e) => { setComponentId(e.target.value ? Number(e.target.value) : null); resetPage(); }} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="">All components</option>
              {(components.data ?? []).filter((c) => !vehicleId || c.vehicle_id === vehicleId).map((c) => <option key={c.id} value={c.id}>{c.component_serial_number ?? `#${c.id}`}</option>)}
            </select>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={unreadOnly} onChange={(e) => { setUnreadOnly(e.target.checked); resetPage(); }} className="h-4 w-4 rounded border-slate-300" />
              Unread only
            </label>
            <select value={groupBy} onChange={(e) => setGroupBy(e.target.value as 'severity' | 'category' | 'none')} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
              <option value="severity">Group by severity</option>
              <option value="category">Group by category</option>
              <option value="none">No grouping</option>
            </select>
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search title/message…"
              className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
            <button type="button" onClick={() => { setCategory('ALL'); setSeverity('ALL'); setVehicleId(null); setComponentId(null); setUnreadOnly(false); setSearch(''); setGroupBy('severity'); resetPage(); }} className="inline-flex h-9 items-center gap-1 rounded-lg border border-slate-200 px-3 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
              Clear
            </button>
          </div>
        </Card>
      </div>

      <div className="mt-6">
        {list.isLoading ? (
          <Loading label="Loading notifications…" />
        ) : list.isError ? (
          <EmptyState title="Failed to load" description="Could not retrieve notifications." />
        ) : filtered.length === 0 ? (
          <EmptyState title="No notifications" description="No notifications match the current filters." />
        ) : (
          <div className="space-y-4">
            {grouped.map((g) => (
              <Card key={g.key} title={`${g.key} (${g.items.length})`}>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                      <tr>
                        <th className="pb-2">Severity</th>
                        <th className="pb-2">Category</th>
                        <th className="pb-2">Title</th>
                        <th className="pb-2">Vehicle/Component</th>
                        <th className="pb-2">Status</th>
                        <th className="pb-2">Count</th>
                        <th className="pb-2">Last seen</th>
                        <th className="pb-2">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {g.items.map((n) => (
                        <tr key={n.notification_id}>
                          <td className="py-2"><StatusBadge label={n.severity} tone={n.severity === 'CRITICAL' ? 'danger' : n.severity === 'HIGH' ? 'warning' : n.severity === 'MEDIUM' ? 'info' : n.severity === 'LOW' ? 'success' : 'neutral'} /></td>
                          <td className="py-2">{n.category}</td>
                          <td className="py-2 font-medium">{n.title}</td>
                          <td className="py-2">{n.vehicle_id ?? '—'} / {n.component_id ?? '—'}</td>
                          <td className="py-2">{n.status}</td>
                          <td className="py-2">{n.occurrence_count}</td>
                          <td className="py-2">{n.last_seen ? parseUtcDate(n.last_seen)?.toLocaleString() ?? '—' : '—'}</td>
                          <td className="py-2">
                            <div className="flex items-center gap-1">
                              <button type="button" onClick={() => setDetail(n)} className="rounded px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 dark:text-blue-400 dark:hover:bg-blue-950/40">View</button>
                              {n.status === 'UNREAD' && (
                                <button type="button" onClick={() => handleRead(n)} className="rounded px-2 py-1 text-xs text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800">Read</button>
                              )}
                              {(n.status === 'UNREAD' || n.status === 'READ') && (
                                <button type="button" onClick={() => handleAck(n)} className="rounded px-2 py-1 text-xs text-emerald-600 hover:bg-emerald-50 dark:text-emerald-400 dark:hover:bg-emerald-950/40">Ack</button>
                              )}
                              {n.status !== 'RESOLVED' && (
                                <>
                                  <button type="button" onClick={() => { setActionError(null); setReason(''); setAction({ n, type: 'resolve' }); }} className="rounded px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 dark:text-blue-400 dark:hover:bg-blue-950/40">Resolve</button>
                                  <button type="button" onClick={() => { setActionError(null); setReason(''); setAction({ n, type: 'dismiss' }); }} className="rounded px-2 py-1 text-xs text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800">Dismiss</button>
                                </>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            ))}
          </div>
        )
      }

      {/* Pagination */}
      <div className="mt-6 flex items-center justify-between text-sm">
        <span className="text-slate-500 dark:text-slate-400">
          Page {page + 1} of {totalPages} · {total} total
        </span>
        <div className="flex items-center gap-2">
          <button type="button" disabled={page === 0} onClick={() => setPage((p) => Math.max(0, p - 1))} className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-50 dark:border-slate-700">Prev</button>
          <button type="button" disabled={page >= totalPages - 1} onClick={() => setPage((p) => p + 1)} className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-50 dark:border-slate-700">Next</button>
        </div>
      </div>

      <NotificationDetailDrawer notification={detail} onClose={() => setDetail(null)} />

      {action && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setAction(null)} aria-hidden="true" />
          <div className="relative w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-base font-semibold text-slate-900 dark:text-white">
              {action.type === 'resolve' ? 'Resolve notification' : 'Dismiss notification'}
            </h3>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{action.n.title}</p>
            <div className="mt-3">
              <label className="text-sm font-medium text-slate-700 dark:text-slate-200">
                Reason {action.type === 'resolve' ? '(required)' : '(optional)'}
              </label>
              <textarea
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                rows={3}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
            </div>
            {actionError && <p className="mt-3 text-sm text-red-600 dark:text-red-400">{actionError}</p>}
            <div className="mt-5 flex justify-end gap-2">
              <button type="button" onClick={() => setAction(null)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
                Cancel
              </button>
              <button
                type="button"
                onClick={handleAction}
                disabled={resolve.isPending || dismiss.isPending || (action.type === 'resolve' && !reason.trim())}
                className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {resolve.isPending || dismiss.isPending ? 'Updating…' : 'Confirm'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
    </div>
  );
}

function KpiCard({ label, value, tone }: { label: string; value: string | number; tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info' }) {
  const cls = tone === 'success' ? 'text-emerald-600 dark:text-emerald-400' : tone === 'warning' ? 'text-amber-600 dark:text-amber-400' : tone === 'danger' ? 'text-red-600 dark:text-red-400' : tone === 'info' ? 'text-blue-600 dark:text-blue-400' : 'text-slate-900 dark:text-white';
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">{label}</p>
      <p className={`mt-2 text-2xl font-semibold tracking-tight ${cls}`}>{value}</p>
    </div>
  );
}