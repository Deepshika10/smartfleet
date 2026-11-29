import { useMemo } from 'react';

import { useComponents } from '../hooks/useComponents';
import { useMaintenanceLatest } from '../hooks/useMaintenance';
import { useVehicles } from '../hooks/useVehicles';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { Loading } from '../components/ui/Loading';
import { PageHeader } from '../components/ui/PageHeader';
import { StatusBadge } from '../components/ui/StatusBadge';
import { KpiCard } from '../components/domain/KpiCard';

const PRIORITY_ORDER: Record<string, number> = {
  URGENT: 0,
  HIGH: 1,
  MEDIUM: 2,
  LOW: 3,
  MONITOR: 4,
};

const priorityTone = (p: string) => {
  switch (p) {
    case 'URGENT':
      return 'danger' as const;
    case 'HIGH':
      return 'warning' as const;
    case 'MEDIUM':
      return 'info' as const;
    case 'LOW':
      return 'success' as const;
    default:
      return 'neutral' as const;
  }
};

const healthTone = (s: string | null) => {
  switch (s) {
    case 'CRITICAL':
      return 'danger' as const;
    case 'WARNING':
      return 'warning' as const;
    case 'GOOD':
      return 'info' as const;
    case 'HEALTHY':
      return 'success' as const;
    default:
      return 'neutral' as const;
  }
};

export default function OverviewPage() {
  const vehicles = useVehicles();
  const components = useComponents();
  const maintenance = useMaintenanceLatest();

  const isLoading = vehicles.isLoading || components.isLoading || maintenance.isLoading;
  const isError = vehicles.isError || components.isError || maintenance.isError;

  const recs = useMemo(() => maintenance.data?.recommendations ?? [], [maintenance.data]);

  const priorityCounts = useMemo(() => {
    const counts: Record<string, number> = { URGENT: 0, HIGH: 0, MEDIUM: 0, LOW: 0, MONITOR: 0 };
    for (const r of recs) counts[r.priority] = (counts[r.priority] ?? 0) + 1;
    return counts;
  }, [recs]);

  const healthCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const r of recs) {
      const key = r.health_status ?? 'Unknown';
      counts[key] = (counts[key] ?? 0) + 1;
    }
    return counts;
  }, [recs]);

  const attention = useMemo(
    () =>
      [...recs]
        .filter((r) => r.priority === 'URGENT' || r.priority === 'HIGH')
        .sort((a, b) => (PRIORITY_ORDER[a.priority] ?? 9) - (PRIORITY_ORDER[b.priority] ?? 9))
        .slice(0, 10),
    [recs]
  );

  if (isLoading) {
    return (
      <div>
        <PageHeader title="Fleet Overview" description="Loading fleet data…" />
        <Loading label="Fetching vehicles, components and maintenance…" />
      </div>
    );
  }

  if (isError) {
    return (
      <div>
        <PageHeader title="Fleet Overview" description="Fleet-wide status and attention items." />
        <EmptyState title="Failed to load data" description="Could not retrieve fleet data. Check the backend connection." />
      </div>
    );
  }

  const totalVehicles = vehicles.data?.length ?? 0;
  const totalComponents = components.data?.length ?? 0;
  const assessed = recs.length;
  const attentionCount = attention.length;
  const urgentCount = priorityCounts.URGENT ?? 0;

  return (
    <div>
      <PageHeader title="Fleet Overview" description="Fleet-wide status, health distribution, and maintenance attention." />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard label="Total vehicles" value={totalVehicles} />
        <KpiCard label="Total components" value={totalComponents} />
        <KpiCard label="Assessed components" value={assessed} hint="From latest maintenance run" />
        <KpiCard label="Requiring attention" value={attentionCount} tone={attentionCount > 0 ? 'warning' : 'success'} />
        <KpiCard label="Urgent" value={urgentCount} tone={urgentCount > 0 ? 'danger' : 'success'} />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card title="Health distribution" description="Among assessed components only.">
          {assessed === 0 ? (
            <EmptyState title="No assessments" description="Run the maintenance schedule to populate health distribution." />
          ) : (
            <div className="space-y-2">
              {Object.entries(healthCounts).map(([status, count]) => {
                const pct = Math.round((count / assessed) * 100);
                return (
                  <div key={status} className="flex items-center gap-3">
                    <StatusBadge label={status} tone={healthTone(status)} />
                    <div className="h-2 flex-1 rounded-full bg-slate-100 dark:bg-slate-800">
                      <div
                        className="h-2 rounded-full bg-blue-500"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <span className="w-12 text-right text-sm text-slate-600 dark:text-slate-300">{count}</span>
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        <Card title="Maintenance priority summary" description="From latest maintenance run.">
          {recs.length === 0 ? (
            <EmptyState title="No maintenance run" description="Run POST /maintenance-schedule/run to generate recommendations." />
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              {(['URGENT', 'HIGH', 'MEDIUM', 'LOW', 'MONITOR'] as const).map((p) => (
                <div key={p} className="rounded-lg border border-slate-200 p-3 text-center dark:border-slate-800">
                  <p className="text-xs font-medium text-slate-500 dark:text-slate-400">{p}</p>
                  <p className="mt-1 text-xl font-semibold">{priorityCounts[p] ?? 0}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <div className="mt-6">
        <Card title="Components requiring attention" description="Top URGENT/HIGH items from the latest maintenance run.">
          {attention.length === 0 ? (
            <EmptyState title="No urgent items" description="No components currently require immediate attention." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  <tr>
                    <th className="pb-2">Vehicle</th>
                    <th className="pb-2">Component</th>
                    <th className="pb-2">Health</th>
                    <th className="pb-2">Priority</th>
                    <th className="pb-2">RUL (days)</th>
                    <th className="pb-2">Failure prob.</th>
                    <th className="pb-2">Stale</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {attention.map((r) => (
                    <tr key={`${r.vehicle_id}-${r.component_id}`}>
                      <td className="py-2 font-medium">{r.vehicle_identifier}</td>
                      <td className="py-2">{r.component_type ?? r.component_id}</td>
                      <td className="py-2">
                        <StatusBadge label={r.health_status ?? '—'} tone={healthTone(r.health_status)} />
                      </td>
                      <td className="py-2">
                        <StatusBadge label={r.priority} tone={priorityTone(r.priority)} />
                      </td>
                      <td className="py-2">{r.predicted_rul_days != null ? r.predicted_rul_days.toFixed(1) : '—'}</td>
                      <td className="py-2">{r.failure_probability != null ? r.failure_probability.toFixed(4) : '—'}</td>
                      <td className="py-2">{r.stale_assessment ? 'Yes' : 'No'}</td>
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