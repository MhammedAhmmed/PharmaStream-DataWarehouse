import type { Severity } from '../types';

const styles: Record<Severity, string> = {
  low: 'bg-green-100 text-green-800 border border-green-200',
  medium: 'bg-yellow-100 text-yellow-800 border border-yellow-200',
  high: 'bg-orange-100 text-orange-800 border border-orange-200',
  critical: 'bg-red-100 text-red-800 border border-red-200',
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold uppercase tracking-wide ${styles[severity]}`}>
      {severity}
    </span>
  );
}
