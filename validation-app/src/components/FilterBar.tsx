import { Filter } from 'lucide-react';
import type { Filters, Severity, Status, StreamType } from '../types';

const SEVERITIES: Severity[] = ['low', 'medium', 'high', 'critical'];
const STATUSES: Status[] = ['OPEN', 'REVIEWED', 'FALSE_POSITIVE', 'CONFIRMED'];
const STREAM_TYPES: StreamType[] = [
  'medicine_creation', 'stock_order', 'factory_to_stock',
  'pharmacy_order', 'stock_to_pharmacy', 'prescription', 'prescription_dispensing',
];

const streamLabel = (s: string) =>
  s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());

interface Props {
  filters: Filters;
  onChange: (f: Filters) => void;
}

export function FilterBar({ filters, onChange }: Props) {
  function set<K extends keyof Filters>(key: K, val: Filters[K]) {
    onChange({ ...filters, [key]: val });
  }

  const selectClass = 'border border-green-200 rounded-lg px-3 py-2 text-sm text-slate-700 bg-white focus:outline-none focus:ring-2 focus:ring-green-300 focus:border-green-400 transition-colors cursor-pointer';

  return (
    <div className="flex flex-wrap items-center gap-3 bg-white border border-green-100 rounded-xl px-4 py-3 shadow-sm">
      <div className="flex items-center gap-1.5 text-green-700 font-medium text-sm mr-1">
        <Filter size={15} />
        <span>Filters</span>
      </div>

      <select value={filters.severity} onChange={(e) => set('severity', e.target.value as Filters['severity'])} className={selectClass}>
        <option value="">All Severities</option>
        {SEVERITIES.map((s) => <option key={s} value={s}>{s.charAt(0).toUpperCase() + s.slice(1)}</option>)}
      </select>

      <select value={filters.status} onChange={(e) => set('status', e.target.value as Filters['status'])} className={selectClass}>
        <option value="">All Statuses</option>
        {STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>)}
      </select>

      <select value={filters.stream_type} onChange={(e) => set('stream_type', e.target.value as Filters['stream_type'])} className={selectClass}>
        <option value="">All Stream Types</option>
        {STREAM_TYPES.map((s) => <option key={s} value={s}>{streamLabel(s)}</option>)}
      </select>

      {(filters.severity || filters.status || filters.stream_type) && (
        <button onClick={() => onChange({ severity: '', status: '', stream_type: '' })} className="text-xs text-green-600 hover:text-green-800 underline underline-offset-2 transition-colors">
          Clear all
        </button>
      )}
    </div>
  );
}
