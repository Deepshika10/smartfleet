import { useMemo, useState } from 'react';

import { useComponents } from '../hooks/useComponents';
import { useMaintenanceLatest, useRunMaintenance, useUpdateMaintenanceStatus } from '../hooks/useMaintenance';
import { useVehicles } from '../hooks/useVehicles';
import type { MaintenanceRecommendation } from '../types/maintenance';
import { MaintenanceDetailDrawer } from '../components/maintenance/MaintenanceDetailDrawer';
import { MaintenanceFilters } from '../components/maintenance/MaintenanceFilters';
import { MaintenanceTable } from '../components/maintenance/MaintenanceTable';
import { StatusTransitionModal } from '../components/maintenance/StatusTransitionModal';
import { KpiCard } from '../components/maintenance/KpiCard';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { Loading } from '../components/ui/Loading';
import { PageHeader } from '../components/ui/PageHeader';
import { parseUtcDate } from '../utils/formatters';

const PRIORITY_ORDER: Record<string, number> = { URGENT: 0, HIGH: 1, MEDIUM: 2, LOW: 3, MONITOR: 4 };

export default function MaintenancePage() {
  const vehicles = useVehicles();
  const components = useComponents();
  const maintenance = useMaintenanceLatest();
  const runMaintenance = useRunMaintenance();
  const updateStatus = useUpdateMaintenanceStatus();

  const [vehicleId, setVehicleId] = useState<number | null>(null);
  const [componentId, setComponentId] = useState<number | null>(null);
  const [priority, setPriority] = useState('ALL');
  const [status, setStatus] = useState('ALL');
  const [search, setSearch] = useState('');

  const [detailRec, setDetailRec] = useState<MaintenanceRecommendation | null>(null);
  const [pendingTransition, setPendingTransition] = useState<{ rec: MaintenanceRecommendation; target: 'APPROVED' | 'COMPLETED' | 'CANCELLED' } | null>(null);
  const [transitionError, setTransitionError] = useState<string | null>(null);

  const run = maintenance.data;
  const recs = useMemo(() => run?.recommendations ?? [], [run]);

  const filtered = useMemo(() => {
    return recs.filter((r) => {
      if (vehicleId && r.vehicle_id !== vehicleId) return false;
      if (componentId && r.component_id !== componentId) return false;
      if (priority !== 'ALL' && r.priority !== priority) return false;
      if (status !== 'ALL' && r.status !== status) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        const hay = `${r.vehicle_identifier} ${r.component_serial_number ?? ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [recs, vehicleId, componentId, priority, status, search]);

  const summary = run?.summary ?? {};
  const total = recs.length;
  const urgent = summary.URGENT ?? recs.filter((r) => r.priority === 'URGENT').length;
  const high = summary.HIGH ?? recs.filter((r) => r.priority === 'HIGH').length;
  const pendingCount = recs.filter((r) => r.status === 'PENDING').length;
  const staleCount = recs.filter((r) => r.stale_assessment).length;

  const sorted = useMemo(
    () => [...filtered].sort((a, b) => (PRIORITY_ORDER[a.priority] ?? 9) - (PRIORITY_ORDER[b.priority] ?? 9) || (a.rank_position ?? 0) - (b.rank_position ?? 0)),
    [filtered]
  );

  const handleRun = async () => {
    try {
      await runMaintenance.mutateAsync({});
    } catch {
      // error surfaced via mutation state
    }
  };

  const handleAction = (rec: MaintenanceRecommendation, target: 'APPROVED' | 'COMPLETED' | 'CANCELLED') => {
    setTransitionError(null);
    setPendingTransition({ rec, target });
  };

  const handleConfirmTransition = async () => {
    if (!pendingTransition) return;
    setTransitionError(null);
    try {
      await updateStatus.mutateAsync({
        recommendationId: pendingTransition.rec.recommendation_id,
        status: pendingTransition.target,
      });
      setPendingTransition(null);
    } catch (e) {
      setTransitionError(e instanceof Error ? e.message : 'Status update failed');
    }
  };

  const clearFilters = () => {
    setVehicleId(null);
    setComponentId(null);
    setPriority('ALL');
    setStatus('ALL');
    setSearch('');
  };

  if (vehicles.isLoading || components.isLoading || maintenance.isLoading) {
    return (
      <div>
        <PageHeader title="Maintenance" description="Loading maintenance schedule…" />
        <Loading label="Fetching maintenance data…" />
      </div>
    );
  }

  if (vehicles.isError || components.isError || maintenance.isError) {
    return (
      <div>
        <PageHeader title="Maintenance" description="Maintenance scheduling and status tracking." />
        <EmptyState title="Failed to load" description="Could not retrieve maintenance data. Check the backend connection." />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Maintenance"
        description="Fleet maintenance recommendations and approval workflow."
        actions={
          <>
            <button
              type="button"
              onClick={() => maintenance.refetch()}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              Refresh
            </button>
            <button
              type="button"
              onClick={handleRun}
              disabled={runMaintenance.isPending}
              className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {runMaintenance.isPending ? 'Generating…' : 'Run maintenance schedule'}
            </button>
          </>
        }
      />

      {runMaintenance.isSuccess && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          Maintenance schedule generated: {runMaintenance.data?.recommendations?.length ?? 0} recommendations.
        </div>
      )}
      {runMaintenance.isError && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
          {runMaintenance.error instanceof Error ? runMaintenance.error.message : 'Failed to run maintenance schedule'}
        </div>
      )}

      {run ? (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            <KpiCard label="Total" value={total} />
            <KpiCard label="Urgent" value={urgent} tone={urgent > 0 ? 'danger' : 'success'} />
            <KpiCard label="High" value={high} tone={high > 0 ? 'warning' : 'success'} />
            <KpiCard label="Pending" value={pendingCount} tone={pendingCount > 0 ? 'info' : 'neutral'} />
            <KpiCard label="Stale" value={staleCount} tone={staleCount > 0 ? 'warning' : 'success'} />
            <KpiCard label="Last run" value={parseUtcDate(run.generated_at)?.toLocaleTimeString() ?? '—'} />
          </div>

          <div className="mt-6">
            <MaintenanceFilters
              vehicles={vehicles.data ?? []}
              components={components.data ?? []}
              vehicleId={vehicleId}
              componentId={componentId}
              priority={priority}
              status={status}
              search={search}
              onVehicleChange={setVehicleId}
              onComponentChange={setComponentId}
              onPriorityChange={setPriority}
              onStatusChange={setStatus}
              onSearchChange={setSearch}
              onClear={clearFilters}
            />
          </div>

          <div className="mt-6">
            <Card title="Maintenance recommendations" description={`Run ${run.run_id} · ${filtered.length} of ${total} shown`}>
              {sorted.length === 0 ? (
                <EmptyState title="No matching recommendations" description="Adjust filters or run a new maintenance schedule." />
              ) : (
                <MaintenanceTable items={sorted} onView={setDetailRec} onAction={handleAction} />
              )}
            </Card>
          </div>
        </>
      ) : (
        <EmptyState title="No maintenance schedule" description="Run the maintenance schedule to generate recommendations." />
      )}

      <MaintenanceDetailDrawer rec={detailRec} onClose={() => setDetailRec(null)} />
      <StatusTransitionModal
        rec={pendingTransition?.rec ?? null}
        target={pendingTransition?.target ?? null}
        onConfirm={handleConfirmTransition}
        onCancel={() => { setPendingTransition(null); setTransitionError(null); }}
        loading={updateStatus.isPending}
        error={transitionError}
      />
    </div>
  );
}