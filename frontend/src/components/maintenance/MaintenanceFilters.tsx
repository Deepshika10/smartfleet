import { Search, X } from 'lucide-react';

interface MaintenanceFiltersProps {
  vehicles: { id: number; vehicle_id: string }[];
  components: { id: number; component_serial_number: string | null; vehicle_id: number }[];
  vehicleId: number | null;
  componentId: number | null;
  priority: string;
  status: string;
  search: string;
  onVehicleChange: (v: number | null) => void;
  onComponentChange: (c: number | null) => void;
  onPriorityChange: (p: string) => void;
  onStatusChange: (s: string) => void;
  onSearchChange: (s: string) => void;
  onClear: () => void;
}

const priorities = ['ALL', 'URGENT', 'HIGH', 'MEDIUM', 'LOW', 'MONITOR'];
const statuses = ['ALL', 'PENDING', 'APPROVED', 'COMPLETED', 'CANCELLED'];

export function MaintenanceFilters(props: MaintenanceFiltersProps) {
  const {
    vehicles, components, vehicleId, componentId, priority, status, search,
    onVehicleChange, onComponentChange, onPriorityChange, onStatusChange, onSearchChange, onClear,
  } = props;

  const filteredComponents = vehicleId ? components.filter((c) => c.vehicle_id === vehicleId) : components;

  return (
    <div className="flex flex-wrap items-center gap-3">
      <select
        value={vehicleId ?? ''}
        onChange={(e) => onVehicleChange(e.target.value ? Number(e.target.value) : null)}
        className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
      >
        <option value="">All vehicles</option>
        {vehicles.map((v) => <option key={v.id} value={v.id}>{v.vehicle_id}</option>)}
      </select>

      <select
        value={componentId ?? ''}
        onChange={(e) => onComponentChange(e.target.value ? Number(e.target.value) : null)}
        className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
      >
        <option value="">All components</option>
        {filteredComponents.map((c) => <option key={c.id} value={c.id}>{c.component_serial_number ?? `#${c.id}`}</option>)}
      </select>

      <select value={priority} onChange={(e) => onPriorityChange(e.target.value)} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
        {priorities.map((p) => <option key={p} value={p}>{p}</option>)}
      </select>

      <select value={status} onChange={(e) => onStatusChange(e.target.value)} className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900">
        {statuses.map((s) => <option key={s} value={s}>{s}</option>)}
      </select>

      <div className="relative">
        <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search vehicle/component…"
          className="h-9 rounded-lg border border-slate-200 bg-white pl-8 pr-3 text-sm dark:border-slate-700 dark:bg-slate-900"
        />
      </div>

      <button type="button" onClick={onClear} className="inline-flex h-9 items-center gap-1 rounded-lg border border-slate-200 px-3 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
        <X className="h-4 w-4" /> Clear
      </button>
    </div>
  );
}