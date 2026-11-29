import { Loader2 } from 'lucide-react';

import { cn } from '../../utils/cn';

export function Loading({ className, label = 'Loading…' }: { className?: string; label?: string }) {
  return (
    <div className={cn('flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400', className)}>
      <Loader2 className="h-4 w-4 animate-spin" />
      <span>{label}</span>
    </div>
  );
}