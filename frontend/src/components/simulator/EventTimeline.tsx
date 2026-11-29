import { formatDate } from '../../utils/formatters';
import type { SimulatorEvent } from '../../types/simulator';

interface EventTimelineProps {
  events: SimulatorEvent[];
}

const typeColor: Record<SimulatorEvent['type'], string> = {
  started: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300',
  paused: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
  resumed: 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
  stopped: 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-200',
  reset: 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-200',
  tick_success: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300',
  tick_error: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
};

export function EventTimeline({ events }: EventTimelineProps) {
  if (events.length === 0) {
    return <p className="text-sm text-slate-500 dark:text-slate-400">No simulation events yet.</p>;
  }
  return (
    <div className="max-h-64 space-y-2 overflow-y-auto">
      {events.map((event) => (
        <div key={event.id} className="flex items-start gap-3 rounded-lg border border-slate-200 p-2 dark:border-slate-800">
          <span className={`inline-flex shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${typeColor[event.type]}`}>
            {event.type.replace('_', ' ')}
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-sm text-slate-700 dark:text-slate-200">{event.message}</p>
            <p className="text-xs text-slate-500 dark:text-slate-400">{formatDate(event.timestamp)}</p>
          </div>
        </div>
      ))}
    </div>
  );
}