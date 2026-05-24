import type { Status } from '../types';

const styles: Record<Status, string> = {
  OPEN: 'bg-emerald-100 text-emerald-800 border border-emerald-200',
  REVIEWED: 'bg-sky-100 text-sky-800 border border-sky-200',
  FALSE_POSITIVE: 'bg-slate-100 text-slate-600 border border-slate-200',
  CONFIRMED: 'bg-red-100 text-red-800 border border-red-200',
};

const labels: Record<Status, string> = {
  OPEN: 'Open',
  REVIEWED: 'Reviewed',
  FALSE_POSITIVE: 'False Positive',
  CONFIRMED: 'Confirmed',
};

export function StatusBadge({ status }: { status: Status }) {
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${styles[status]}`}>
      {labels[status]}
    </span>
  );
}
