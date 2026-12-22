import { Truck } from 'lucide-react';

import type { Vehicle } from '../../types/api';
import { cn } from '../../utils/cn';

interface VehicleListProps {
  vehicles: Vehicle[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  /** Optional usage profile label per vehicle_id string (e.g. from simulator config). */
  profileByVehicleId?: Record<string, string>;
}

export function VehicleList({ vehicles, selectedId, onSelect, profileByVehicleId }: VehicleListProps) {
  if (vehicles.length === 0) {
    return <p className="text-sm text-slate-500 dark:text-slate-400">No vehicles registered.</p>;
  }
  return (
    <ul className="space-y-2">
      {vehicles.map((v) => (
        <li key={v.id}>
          <button
            type="button"
            onClick={() => onSelect(v.id)}
            className={cn(
              'w-full rounded-lg border px-3 py-2 text-left text-sm transition-colors',
              selectedId === v.id
                ? 'border-blue-500 bg-blue-50 text-blue-900 dark:border-blue-400 dark:bg-blue-950/40 dark:text-blue-100'
                : 'border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700'
            )}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium">{v.vehicle_id}</span>
              <Truck className="h-4 w-4 text-slate-400" />
            </div>
            <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              {v.vehicle_model} · {v.mileage.toLocaleString()} km
              {profileByVehicleId?.[v.vehicle_id] ? ` · ${profileByVehicleId[v.vehicle_id]} profile` : ''}
            </div>
          </button>
        </li>
      ))}
    </ul>
  );
}