import type { Component } from '../../types/api';
import { cn } from '../../utils/cn';
import { StatusBadge } from '../ui/StatusBadge';

interface ComponentListProps {
  components: Component[];
  selectedId: number | null;
  onSelect: (id: number) => void;
}

export function ComponentList({ components, selectedId, onSelect }: ComponentListProps) {
  if (components.length === 0) {
    return <p className="text-sm text-slate-500 dark:text-slate-400">No components for this vehicle.</p>;
  }
  return (
    <ul className="space-y-2">
      {components.map((c) => {
        const tone =
          c.current_status === 'CRITICAL'
            ? 'danger'
            : c.current_status === 'WARNING'
            ? 'warning'
            : c.current_status === 'HEALTHY'
            ? 'success'
            : 'neutral';
        return (
          <li key={c.id}>
            <button
              type="button"
              onClick={() => onSelect(c.id)}
              className={cn(
                'w-full rounded-lg border px-3 py-2 text-left text-sm transition-colors',
                selectedId === c.id
                  ? 'border-blue-500 bg-blue-50 dark:border-blue-400 dark:bg-blue-950/40'
                  : 'border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700'
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium">{c.component_serial_number ?? `#${c.id}`}</span>
                <StatusBadge label={c.current_status} tone={tone} />
              </div>
              <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">{c.component_type}</div>
            </button>
          </li>
        );
      })}
    </ul>
  );
}