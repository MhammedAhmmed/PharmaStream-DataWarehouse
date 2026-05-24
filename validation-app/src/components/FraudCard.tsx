import { ChevronRight, Clock, Hash, Layers } from 'lucide-react';
import type { FraudEvent } from '../types';
import { SeverityBadge } from './SeverityBadge';
import { StatusBadge } from './StatusBadge';

const streamLabel = (s: string) =>
  s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());

function formatDate(iso: string) {
  return new Date(iso).toLocaleString('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

function scoreColor(score: number) {
  if (score >= 0.7) return 'text-red-600';
  if (score >= 0.5) return 'text-orange-500';
  return 'text-yellow-600';
}

interface Props {
  event: FraudEvent;
  onDetails: (id: number) => void;
}

export function FraudCard({ event, onDetails }: Props) {
  const score = parseFloat(event.fraud_score);

  return (
    <div className="bg-white border border-green-100 rounded-xl shadow-sm hover:shadow-md hover:border-green-300 transition-all duration-200 overflow-hidden group">
      <div className="px-5 py-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2 min-w-0">
            <span className="text-green-700 font-mono text-sm font-semibold bg-green-50 border border-green-100 px-2 py-0.5 rounded-md">
              #{event.id}
            </span>
            <span className="text-slate-700 font-medium text-sm truncate">
              {streamLabel(event.stream_type)}
            </span>
          </div>
          <div className="flex items-center gap-2 flex-shrink-0">
            <SeverityBadge severity={event.max_severity} />
            <StatusBadge status={event.status} />
          </div>
        </div>

        <div className="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Hash size={12} className="text-green-500" />
            <span>Stream ID: <strong className="text-slate-700">{event.stream_id}</strong></span>
          </div>
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Layers size={12} className="text-green-500" />
            <span>Score: <strong className={scoreColor(score)}>{(score * 100).toFixed(0)}%</strong></span>
          </div>
          <div className="flex items-center gap-1.5 text-xs text-slate-500 col-span-2">
            <Clock size={12} className="text-green-500" />
            <span>{formatDate(event.created_at)}</span>
          </div>
        </div>

        {event.flags.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {event.flags.map((f) => (
              <span key={f.id} className="inline-flex items-center gap-1 text-xs bg-slate-50 border border-slate-200 text-slate-600 px-2 py-0.5 rounded-md font-mono">
                {f.rule_id}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="border-t border-green-50 px-5 py-2.5 bg-green-50/30 flex justify-end">
        <button onClick={() => onDetails(event.id)} className="flex items-center gap-1 text-sm text-green-700 hover:text-green-900 font-medium transition-colors group-hover:gap-2">
          Show Details
          <ChevronRight size={15} className="transition-transform group-hover:translate-x-0.5" />
        </button>
      </div>
    </div>
  );
}
