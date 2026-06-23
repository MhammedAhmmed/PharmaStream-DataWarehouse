import { useState } from 'react';
import { X, Download, FileBarChart, AlertTriangle, Loader } from 'lucide-react';
import { generateReport } from '../api';
import type { Filters, Severity, Status, StreamType } from '../types';

const SEVERITIES: Severity[] = ['low', 'medium', 'high', 'critical'];
const STATUSES: Status[] = ['OPEN', 'REVIEWED', 'FALSE_POSITIVE', 'CONFIRMED'];
const STREAM_TYPES: StreamType[] = [
  'medicine_production', 'stock_order', 'factory_transfer',
  'pharmacy_order', 'stock_transfer', 'prescription', 'dispensing',
];

const streamLabel = (s: string) => s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());

interface Props {
  onClose: () => void;
}

export function ReportModal({ onClose }: Props) {
  const [filters, setFilters] = useState<Filters>({ severity: '', status: '', stream_type: '' });
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function set<K extends keyof Filters>(key: K, val: Filters[K]) {
    setFilters((f) => ({ ...f, [key]: val }));
  }

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const blob = await generateReport(filters, dateFrom, dateTo);
      const url = window.URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }));
      const link = document.createElement('a');
      link.href = url;
      const ts = new Date().toISOString().replace(/[-:]/g, '').replace(/\..*/, '').replace('T', '_');
      link.setAttribute('download', `fraud_report_${ts}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      onClose();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  const selectClass = 'w-full border border-green-200 rounded-lg px-3 py-2 text-sm text-slate-700 bg-white focus:outline-none focus:ring-2 focus:ring-green-300 focus:border-green-400 transition-colors cursor-pointer';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
      <div className="bg-white w-full max-w-lg rounded-2xl shadow-2xl border border-green-100">
        <div className="flex items-center justify-between px-6 py-4 border-b border-green-100 bg-gradient-to-r from-green-50 to-white rounded-t-2xl">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-green-100 flex items-center justify-center"><FileBarChart size={18} className="text-green-700" /></div>
            <div>
              <h2 className="text-slate-800 font-bold text-base">Generate Report</h2>
              <p className="text-xs text-slate-500">Configure your report filters and download PDF</p>
            </div>
          </div>
          <button onClick={onClose} className="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-green-100 text-slate-500 hover:text-slate-700 transition-colors"><X size={16} /></button>
        </div>

        <form onSubmit={handleGenerate} className="px-6 py-5 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Date From</label>
              <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)}
                className="w-full border border-green-200 rounded-lg px-3 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-300 focus:border-green-400 bg-white" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Date To</label>
              <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)}
                className="w-full border border-green-200 rounded-lg px-3 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-300 focus:border-green-400 bg-white" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Severity</label>
            <select value={filters.severity} onChange={(e) => set('severity', e.target.value as Filters['severity'])} className={selectClass}>
              <option value="">All Severities</option>
              {SEVERITIES.map((s) => <option key={s} value={s}>{s.charAt(0).toUpperCase() + s.slice(1)}</option>)}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Status</label>
            <select value={filters.status} onChange={(e) => set('status', e.target.value as Filters['status'])} className={selectClass}>
              <option value="">All Statuses</option>
              {STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>)}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Stream Type</label>
            <select value={filters.stream_type} onChange={(e) => set('stream_type', e.target.value as Filters['stream_type'])} className={selectClass}>
              <option value="">All Stream Types</option>
              {STREAM_TYPES.map((s) => <option key={s} value={s}>{streamLabel(s)}</option>)}
            </select>
          </div>

          {error && (
            <div className="flex items-start gap-2 bg-red-50 border border-red-200 rounded-lg px-3 py-2.5 text-xs text-red-700">
              <AlertTriangle size={13} className="mt-0.5 flex-shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex gap-3 pt-1">
            <button type="button" onClick={onClose} className="flex-1 border border-green-200 text-green-700 hover:bg-green-50 text-sm font-semibold py-2.5 rounded-xl transition-colors">Cancel</button>
            <button type="submit" disabled={loading}
              className="flex-1 flex items-center justify-center gap-2 bg-green-600 hover:bg-green-700 disabled:bg-green-400 text-white text-sm font-semibold py-2.5 rounded-xl transition-colors">
              {loading ? (
                <>
                  <Loader size={15} className="animate-spin" /> Generating...
                </>
              ) : (
                <>
                  <Download size={15} /> Generate PDF
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
