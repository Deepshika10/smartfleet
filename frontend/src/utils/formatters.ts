export function parseUtcDate(value: string | null | undefined): Date | null {
  if (!value) return null;
  const trimmed = value.trim();
  // If no timezone info is present, treat the naive timestamp as UTC.
  const hasTimezone = /Z$|[+-]\d{2}:?\d{2}$/.test(trimmed);
  const normalized = hasTimezone ? trimmed : `${trimmed}Z`;
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime())) return null;
  return d;
}

export function formatDate(value: string | null | undefined): string {
  const d = parseUtcDate(value);
  if (!d) return value ?? '—';
  return d.toLocaleString();
}

export function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return value.toLocaleString(undefined, { maximumFractionDigits: digits });
}

export function isStale(timestamp: string | null | undefined, thresholdMs = 5 * 60 * 1000): boolean {
  const d = parseUtcDate(timestamp);
  if (!d) return false;
  return Date.now() - d.getTime() > thresholdMs;
}