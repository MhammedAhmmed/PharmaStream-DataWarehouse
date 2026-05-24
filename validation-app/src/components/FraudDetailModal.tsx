import { useEffect, useState } from 'react';
import {
  X, AlertTriangle, User, Stethoscope, Pill, ClipboardList,
  CheckCircle, Clock, Shield, FileText, ChevronDown, ChevronUp, Send
} from 'lucide-react';
import { fetchFraudDetail, submitReview } from '../api';
import type { FraudDetail } from '../types';
import { SeverityBadge } from './SeverityBadge';
import { StatusBadge } from './StatusBadge';

function formatDate(iso: string) {
  return new Date(iso).toLocaleString('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

function EvidenceTable({ data }: { data: Record<string, unknown> }) {
  return (
    <table className="w-full text-sm border-collapse">
      <tbody>
        {Object.entries(data).map(([k, v]) => (
          <tr key={k} className="border-b border-green-50 last:border-0">
            <td className="py-1.5 pr-4 text-slate-500 font-medium capitalize w-1/3">
              {k.replace(/_/g, ' ')}
            </td>
            <td className="py-1.5 text-slate-800 font-mono text-xs break-all">
              {String(v)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function StreamEventSection({ event }: { event: Record<string, unknown> }) {
  const [open, setOpen] = useState(true);
  const patient = event.patient as Record<string, unknown> | undefined;
  const physician = event.physician as Record<string, unknown> | undefined;
  const medicine = event.medicine as Record<string, unknown> | undefined;

  const baseFields = Object.fromEntries(
    Object.entries(event).filter(([k]) => !['patient', 'physician', 'medicine', 'id'].includes(k))
  );

  return (
    <div className="border border-green-100 rounded-xl overflow-hidden">
      <button onClick={() => setOpen(!open)} className="w-full flex items-center justify-between px-4 py-3 bg-green-50 hover:bg-green-100 transition-colors">
        <div className="flex items-center gap-2 text-green-800 font-semibold text-sm">
          <FileText size={15} />
          Stream Event Details
        </div>
        {open ? <ChevronUp size={15} className="text-green-600" /> : <ChevronDown size={15} className="text-green-600" />}
      </button>
      {open && (
        <div className="px-4 py-3 space-y-4">
          {Object.keys(baseFields).length > 0 && <EvidenceTable data={baseFields as Record<string, unknown>} />}
          {patient && (
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2"><User size={12} />Patient</div>
              <EvidenceTable data={patient} />
            </div>
          )}
          {physician && (
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2"><Stethoscope size={12} />Physician</div>
              <EvidenceTable data={physician} />
            </div>
          )}
          {medicine && (
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2"><Pill size={12} />Medicine</div>
              <EvidenceTable data={medicine} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}

interface Props {
  eventId: number;
  onClose: () => void;
  onReviewed: () => void;
}

export function FraudDetailModal({ eventId, onClose, onReviewed }: Props) {
  const [detail, setDetail] = useState<FraudDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reviewerName, setReviewerName] = useState('');
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [reviewSuccess, setReviewSuccess] = useState(false);

  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchFraudDetail(eventId)
      .then(setDetail)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [eventId]);

  async function handleReview(e: React.FormEvent) {
    e.preventDefault();
    if (!reviewerName.trim() || !notes.trim()) return;
    setSubmitting(true);
    setReviewError(null);
    try {
      await submitReview({ event_id: String(eventId), reviewed_by: reviewerName.trim(), notes: notes.trim() });
      setReviewSuccess(true);
      onReviewed();
      if (detail) {
        setDetail({ ...detail, reviewed_by: reviewerName, reviewed_at: new Date().toISOString(), status: 'REVIEWED' });
      }
    } catch (err) {
      setReviewError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="relative bg-white w-full max-w-2xl rounded-2xl shadow-2xl my-8 border border-green-100">
        <div className="flex items-center justify-between px-6 py-4 border-b border-green-100 bg-gradient-to-r from-green-50 to-white rounded-t-2xl">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-green-100 flex items-center justify-center"><Shield size={18} className="text-green-700" /></div>
            <div>
              <h2 className="text-slate-800 font-bold text-base">Fraud Event #{eventId}</h2>
              <p className="text-xs text-slate-500">Detailed Investigation Report</p>
            </div>
          </div>
          <button onClick={onClose} className="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-green-100 text-slate-500 hover:text-slate-700 transition-colors"><X size={16} /></button>
        </div>

        <div className="px-6 py-5 space-y-5">
          {loading && (
            <div className="flex items-center justify-center py-16">
              <div className="w-8 h-8 border-2 border-green-200 border-t-green-600 rounded-full animate-spin" />
            </div>
          )}

          {error && (
            <div className="flex items-center gap-2 text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3 text-sm">
              <AlertTriangle size={15} />{error}
            </div>
          )}

          {detail && (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="bg-green-50 border border-green-100 rounded-xl px-3 py-2.5">
                  <p className="text-xs text-slate-500 mb-1">Severity</p>
                  <SeverityBadge severity={detail.max_severity} />
                </div>
                <div className="bg-green-50 border border-green-100 rounded-xl px-3 py-2.5">
                  <p className="text-xs text-slate-500 mb-1">Status</p>
                  <StatusBadge status={detail.status} />
                </div>
                <div className="bg-green-50 border border-green-100 rounded-xl px-3 py-2.5">
                  <p className="text-xs text-slate-500 mb-1">Fraud Score</p>
                  <p className="text-sm font-bold text-slate-800">{(parseFloat(detail.fraud_score) * 100).toFixed(0)}%</p>
                </div>
                <div className="bg-green-50 border border-green-100 rounded-xl px-3 py-2.5">
                  <p className="text-xs text-slate-500 mb-1">Stream Type</p>
                  <p className="text-xs font-semibold text-slate-700 capitalize">{detail.stream_type.replace(/_/g, ' ')}</p>
                </div>
              </div>

              <div className="flex flex-wrap gap-3 text-xs text-slate-500">
                <div className="flex items-center gap-1.5">
                  <Clock size={12} className="text-green-500" />
                  Created: <strong className="text-slate-700 ml-0.5">{formatDate(detail.created_at)}</strong>
                </div>
                {detail.reviewed_at && (
                  <div className="flex items-center gap-1.5">
                    <CheckCircle size={12} className="text-green-500" />
                    Reviewed: <strong className="text-slate-700 ml-0.5">{formatDate(detail.reviewed_at)}</strong>
                    {detail.reviewed_by && <span>by <strong className="text-slate-700">{detail.reviewed_by}</strong></span>}
                  </div>
                )}
              </div>

              {detail.notes && detail.notes !== 'there is no notes' && (
                <div className="bg-amber-50 border border-amber-100 rounded-xl px-4 py-3">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-700 mb-1.5"><ClipboardList size={12} />Review Notes</div>
                  <p className="text-sm text-slate-700">{detail.notes}</p>
                </div>
              )}

              {detail.flags.length > 0 && (
                <div>
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">
                    <AlertTriangle size={12} />Triggered Rules ({detail.flags.length})
                  </div>
                  <div className="space-y-2">
                    {detail.flags.map((flag) => (
                      <div key={flag.id} className="border border-orange-100 rounded-xl overflow-hidden">
                        <div className="flex items-center justify-between px-4 py-2.5 bg-orange-50">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-xs font-bold text-orange-800 bg-orange-100 px-2 py-0.5 rounded">{flag.rule_id}</span>
                            <SeverityBadge severity={flag.severity} />
                          </div>
                        </div>
                        <div className="px-4 py-3"><EvidenceTable data={flag.evidence} /></div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {detail.stream_event && <StreamEventSection event={detail.stream_event} />}

              {detail.status === 'OPEN' && !reviewSuccess && (
                <div className="border border-green-200 rounded-xl overflow-hidden">
                  <div className="px-4 py-3 bg-green-50 border-b border-green-100 flex items-center gap-2">
                    <CheckCircle size={15} className="text-green-700" />
                    <span className="text-green-800 font-semibold text-sm">Submit Review</span>
                  </div>
                  <form onSubmit={handleReview} className="px-4 py-4 space-y-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-600 mb-1">Reviewer Name <span className="text-red-500">*</span></label>
                      <input type="text" value={reviewerName} onChange={(e) => setReviewerName(e.target.value)} placeholder="Enter your name" required
                        className="w-full border border-green-200 rounded-lg px-3 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-300 focus:border-green-400 placeholder:text-slate-400 bg-white" />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-600 mb-1">Notes <span className="text-red-500">*</span></label>
                      <textarea value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Describe your findings or decision..." required rows={3}
                        className="w-full border border-green-200 rounded-lg px-3 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-300 focus:border-green-400 placeholder:text-slate-400 bg-white resize-none" />
                    </div>
                    {reviewError && <p className="text-xs text-red-600 flex items-center gap-1"><AlertTriangle size={12} /> {reviewError}</p>}
                    <button type="submit" disabled={submitting || !reviewerName.trim() || !notes.trim()}
                      className="flex items-center gap-2 bg-green-600 hover:bg-green-700 disabled:bg-green-300 text-white text-sm font-semibold px-4 py-2 rounded-lg transition-colors">
                      {submitting ? <div className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" /> : <Send size={14} />}
                      {submitting ? 'Submitting...' : 'Submit Review'}
                    </button>
                  </form>
                </div>
              )}

              {reviewSuccess && (
                <div className="flex items-center gap-2 text-green-700 bg-green-50 border border-green-200 rounded-xl px-4 py-3 text-sm font-medium">
                  <CheckCircle size={15} />Review submitted successfully.
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
