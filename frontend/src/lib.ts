const TZ = 'Asia/Kolkata';

export const fmtTime = (iso: string) =>
  new Date(iso).toLocaleTimeString('en-IN', {
    timeZone: TZ,
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });

export const fmtDateTime = (iso: string) =>
  new Date(iso).toLocaleString('en-IN', { timeZone: TZ, dateStyle: 'medium', timeStyle: 'short' });

/** YYYY-MM-DD for a Date, in Asia/Kolkata. */
export const isoDate = (d: Date) => d.toLocaleDateString('en-CA', { timeZone: TZ });

export const todayIso = () => isoDate(new Date());

export function addDays(iso: string, n: number): string {
  const d = new Date(`${iso}T12:00:00+05:30`);
  d.setUTCDate(d.getUTCDate() + n);
  return isoDate(d);
}

export function mondayOf(iso: string): string {
  const d = new Date(`${iso}T12:00:00+05:30`);
  const dow = (d.getUTCDay() + 6) % 7; // Mon=0
  return addDays(iso, -dow);
}

export const weekday = (iso: string) =>
  new Date(`${iso}T12:00:00+05:30`).toLocaleDateString('en-IN', {
    timeZone: TZ,
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  });

export const STATUS_COLORS: Record<string, string> = {
  BOOKED: 'bg-brand-100 text-brand-900 border-brand-300',
  COMPLETED: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  CANCELLED: 'bg-slate-100 text-slate-500 border-slate-300 line-through',
  NO_SHOW: 'bg-amber-100 text-amber-900 border-amber-300',
};

/** Convert a clinic-local date + HH:mm into an ISO instant string. */
export const toInstant = (date: string, hhmm: string) =>
  new Date(`${date}T${hhmm}:00+05:30`).toISOString();
