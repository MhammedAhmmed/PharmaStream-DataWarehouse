import { useCallback, useEffect, useRef, useState } from 'react';
import { Shield, AlertTriangle, RefreshCw, ChevronDown, FileBarChart } from 'lucide-react';
import { fetchFraudEvents } from './api';
import type { Filters, FraudEvent } from './types';
import { FilterBar } from './components/FilterBar';
import { FraudCard } from './components/FraudCard';
import { FraudDetailModal } from './components/FraudDetailModal';
import { ReportModal } from './components/ReportModal';

const EMPTY_FILTERS: Filters = { severity: '', status: '', stream_type: '' };

export default function App() {
  const [items, setItems] = useState<FraudEvent[]>([]);
  const [totalCount, setTotalCount] = useState<number | null>(null);
  const [hasNext, setHasNext] = useState(false);
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [showReport, setShowReport] = useState(false);

  const cursorRef = useRef<string | null>(null);
  const filtersRef = useRef(filters);
  filtersRef.current = filters;

  const load = async (newFilters: Filters, reset: boolean) => {
    if (reset) {
      setLoading(true);
      setItems([]);
      cursorRef.current = null;
      setHasNext(false);
      setTotalCount(null);
    } else {
      setLoadingMore(true);
    }
    setError(null);
    try {
      const nextCursor = reset ? null : cursorRef.current;
      const res = await fetchFraudEvents(newFilters, nextCursor);
      setItems((prev) => (reset ? res.items : [...prev, ...res.items]));
      setTotalCount(res.count);
      setHasNext(res.has_next);
      cursorRef.current = res.next_cursor ?? null;
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  };

  useEffect(() => {
    load(EMPTY_FILTERS, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function handleFilterChange(newFilters: Filters) {
    setFilters(newFilters);
    load(newFilters, true);
  }

  function handleLoadMore() {
    load(filtersRef.current, false);
  }

  function handleReviewed() {
    load(filtersRef.current, true);
  }

  const isFiltered = filters.severity || filters.status || filters.stream_type;

  return (
    <div className="min-h-screen bg-gradient-to-br from-green-50 via-white to-emerald-50">
      <header className="bg-white border-b border-green-100 shadow-sm sticky top-0 z-40">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-green-600 flex items-center justify-center shadow-md">
              <Shield size={20} className="text-white" />
            </div>
            <div>
              <h1 className="text-slate-800 font-bold text-lg leading-tight">Medical Fraud Detection</h1>
              <p className="text-xs text-slate-500">Real-time stream monitoring &amp; flagged events</p>
            </div>
          </div>
          <button onClick={() => setShowReport(true)}
            className="flex items-center gap-2 bg-green-600 hover:bg-green-700 text-white text-sm font-semibold px-4 py-2 rounded-xl shadow-sm transition-colors">
            <FileBarChart size={15} />
            Generate Report
          </button>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-5">
        {totalCount !== null && (
          <div className="flex items-center gap-2 text-sm text-slate-500">
            <span className="font-semibold text-slate-700 text-base">{totalCount}</span>
            flagged event{totalCount !== 1 ? 's' : ''} total
            {isFiltered && <span className="text-green-600">(filtered)</span>}
          </div>
        )}

        <FilterBar filters={filters} onChange={handleFilterChange} />

        {loading && (
          <div className="flex items-center justify-center py-20">
            <div className="flex flex-col items-center gap-3">
              <div className="w-10 h-10 rounded-full animate-spin" style={{ borderWidth: 3, borderStyle: 'solid', borderColor: '#bbf7d0', borderTopColor: '#16a34a' }} />
              <span className="text-sm text-slate-500">Loading flagged events...</span>
            </div>
          </div>
        )}

        {error && !loading && (
          <div className="flex items-center gap-3 bg-red-50 border border-red-200 text-red-700 rounded-xl px-5 py-4">
            <AlertTriangle size={18} className="flex-shrink-0" />
            <div>
              <p className="font-semibold text-sm">Failed to load events</p>
              <p className="text-xs mt-0.5">{error}</p>
            </div>
            <button onClick={() => load(filters, true)} className="ml-auto flex items-center gap-1.5 text-xs font-semibold text-red-600 hover:text-red-800 transition-colors">
              <RefreshCw size={13} />Retry
            </button>
          </div>
        )}

        {!loading && !error && items.length === 0 && (
          <div className="flex flex-col items-center justify-center py-20 text-center">
            <div className="w-16 h-16 rounded-2xl bg-green-100 flex items-center justify-center mb-4">
              <Shield size={28} className="text-green-400" />
            </div>
            <p className="text-slate-600 font-semibold">No flagged events found</p>
            <p className="text-slate-400 text-sm mt-1">Try adjusting your filters or check back later.</p>
          </div>
        )}

        {!loading && items.length > 0 && (
          <div className="space-y-3">
            {items.map((event) => (
              <FraudCard key={event.id} event={event} onDetails={setSelectedId} />
            ))}
          </div>
        )}

        {hasNext && !loading && (
          <div className="flex justify-center pt-2">
            <button onClick={handleLoadMore} disabled={loadingMore}
              className="flex items-center gap-2 border border-green-300 text-green-700 hover:bg-green-50 font-semibold text-sm px-6 py-2.5 rounded-xl transition-colors disabled:opacity-60">
              {loadingMore ? (
                <div className="w-4 h-4 rounded-full animate-spin" style={{ borderWidth: 2, borderStyle: 'solid', borderColor: '#bbf7d0', borderTopColor: '#16a34a' }} />
              ) : (
                <ChevronDown size={15} />
              )}
              {loadingMore ? 'Loading...' : 'Load More'}
            </button>
          </div>
        )}
      </main>

      {selectedId !== null && (
        <FraudDetailModal eventId={selectedId} onClose={() => setSelectedId(null)} onReviewed={handleReviewed} />
      )}
      {showReport && <ReportModal onClose={() => setShowReport(false)} />}
    </div>
  );
}
