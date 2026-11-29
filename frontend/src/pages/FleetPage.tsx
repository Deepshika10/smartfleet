import { useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';

import { useComponents } from '../hooks/useComponents';
import { useDigitalTwin, useRefreshDigitalTwin } from '../hooks/useDigitalTwin';
import { useMaintenanceLatest } from '../hooks/useMaintenance';
import { useVehicles } from '../hooks/useVehicles';
import { ComponentList } from '../components/domain/ComponentList';
import { DigitalTwinCard } from '../components/domain/DigitalTwinCard';
import { MaintenanceSummaryCard } from '../components/domain/MaintenanceSummaryCard';
import { VehicleList } from '../components/domain/VehicleList';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { Loading } from '../components/ui/Loading';
import { PageHeader } from '../components/ui/PageHeader';

export default function FleetPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const vehicles = useVehicles();
  const components = useComponents();
  const maintenance = useMaintenanceLatest();

  const selectedVehicleId = Number(searchParams.get('vehicle')) || null;
  const selectedComponentId = Number(searchParams.get('component')) || null;

  const vehicleList = vehicles.data ?? [];
  const componentList = (components.data ?? []).filter((c) => c.vehicle_id === selectedVehicleId);

  // Reset invalid selection
  const effectiveVehicleId =
    selectedVehicleId && vehicleList.some((v) => v.id === selectedVehicleId)
      ? selectedVehicleId
      : vehicleList[0]?.id ?? null;

  const effectiveComponentId =
    selectedComponentId && componentList.some((c) => c.id === selectedComponentId)
      ? selectedComponentId
      : componentList[0]?.id ?? null;

  const twin = useDigitalTwin(effectiveVehicleId, effectiveComponentId);
  const refreshTwin = useRefreshDigitalTwin();

  const recommendation = useMemo(() => {
    if (!maintenance.data?.recommendations || effectiveVehicleId === null || effectiveComponentId === null) return null;
    return (
      maintenance.data.recommendations.find(
        (r) => r.vehicle_id === effectiveVehicleId && r.component_id === effectiveComponentId
      ) ?? null
    );
  }, [maintenance.data, effectiveVehicleId, effectiveComponentId]);

  const handleSelectVehicle = (id: number) => {
    const params = new URLSearchParams(searchParams);
    params.set('vehicle', String(id));
    params.delete('component');
    setSearchParams(params, { replace: true });
  };

  const handleSelectComponent = (id: number) => {
    const params = new URLSearchParams(searchParams);
    if (effectiveVehicleId !== null) params.set('vehicle', String(effectiveVehicleId));
    params.set('component', String(id));
    setSearchParams(params, { replace: true });
  };

  const handleRefresh = () => {
    if (effectiveVehicleId === null || effectiveComponentId === null) return;
    refreshTwin.mutate({ vehicleId: effectiveVehicleId, componentId: effectiveComponentId });
  };

  const isLoading = vehicles.isLoading || components.isLoading;

  if (isLoading) {
    return (
      <div>
        <PageHeader title="Fleet" description="Vehicle and component monitoring." />
        <Loading label="Loading fleet…" />
      </div>
    );
  }

  if (vehicles.isError || components.isError) {
    return (
      <div>
        <PageHeader title="Fleet" description="Vehicle and component monitoring." />
        <EmptyState title="Failed to load fleet" description="Could not retrieve vehicles or components." />
      </div>
    );
  }

  return (
    <div>
      <PageHeader title="Fleet" description="Select a vehicle and component to inspect its Digital Twin and maintenance status." />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-3">
          <Card title="Vehicles">
            <VehicleList vehicles={vehicleList} selectedId={effectiveVehicleId} onSelect={handleSelectVehicle} />
          </Card>
        </div>

        <div className="lg:col-span-3">
          <Card title="Components">
            {effectiveVehicleId === null ? (
              <EmptyState title="No vehicle selected" description="Select a vehicle to view its components." />
            ) : componentList.length === 0 ? (
              <EmptyState title="No components" description="This vehicle has no registered components." />
            ) : (
              <ComponentList components={componentList} selectedId={effectiveComponentId} onSelect={handleSelectComponent} />
            )}
          </Card>
        </div>

        <div className="lg:col-span-6 space-y-6">
          {effectiveVehicleId === null || effectiveComponentId === null ? (
            <EmptyState title="Select a component" description="Choose a vehicle and component to view details." />
          ) : (
            <>
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-700 dark:text-slate-200">
                  Component #{effectiveComponentId}
                </h2>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleRefresh}
                  disabled={refreshTwin.isPending}
                >
                  {refreshTwin.isPending ? 'Refreshing…' : 'Refresh Digital Twin'}
                </Button>
              </div>
              {refreshTwin.isError && (
                <p className="text-sm text-red-600 dark:text-red-400">
                  {refreshTwin.error instanceof Error ? refreshTwin.error.message : 'Refresh failed'}
                </p>
              )}
              {refreshTwin.isSuccess && (
                <p className="text-sm text-emerald-600 dark:text-emerald-400">Digital Twin refreshed.</p>
              )}
              <DigitalTwinCard
                data={twin.data}
                isLoading={twin.isLoading}
                isError={twin.isError}
                onRetry={() => twin.refetch()}
                onRefresh={handleRefresh}
                refreshing={refreshTwin.isPending}
              />
              <MaintenanceSummaryCard
                recommendation={recommendation}
                isLoading={maintenance.isLoading}
                isError={maintenance.isError}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}