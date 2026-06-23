import type { Filters, FraudDetail, FraudListResponse, ReviewPayload } from './types';

const BASE = '/api';

export async function fetchFraudEvents(
  filters: Filters,
  cursor: string | null
): Promise<FraudListResponse> {
  const params = new URLSearchParams();
  if (filters.severity) params.set('severity', filters.severity);
  if (filters.status) params.set('status', filters.status);
  if (filters.stream_type) params.set('stream_type', filters.stream_type);
  if (cursor) params.set('next_cursor', cursor);

  const qs = params.toString();
  const url = `${BASE}/flagged-events/${qs ? `?${qs}` : '/'}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to fetch events: ${res.status}`);
  return res.json();
}

export async function fetchFraudDetail(id: number): Promise<FraudDetail> {
  const res = await fetch(`${BASE}/flagged-events/${id}/`);
  if (!res.ok) throw new Error(`Failed to fetch event ${id}: ${res.status}`);
  return res.json();
}

export async function submitReview(payload: ReviewPayload): Promise<void> {
  const res = await fetch(`${BASE}/review/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Review failed: ${res.status}`);
}

export async function generateReport(
  filters: Filters,
  dateFrom: string,
  dateTo: string
): Promise<Blob> {
  const params = new URLSearchParams();
  if (filters.severity) params.set('severity', filters.severity);
  if (filters.status) params.set('status', filters.status);
  if (filters.stream_type) params.set('stream_type', filters.stream_type);
  if (dateFrom) params.set('date_from', dateFrom);
  if (dateTo) params.set('date_to', dateTo);

  const qs = params.toString();
  const url = `${BASE}/flagged-events/report/${qs ? `?${qs}` : ''}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to generate report: ${res.status}`);
  return res.blob();
}
