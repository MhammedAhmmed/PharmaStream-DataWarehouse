export type Severity = 'low' | 'medium' | 'high' | 'critical';
export type Status = 'OPEN' | 'REVIEWED' | 'FALSE_POSITIVE' | 'CONFIRMED';
export type StreamType =
  | 'medicine_creation'
  | 'stock_order'
  | 'factory_to_stock'
  | 'pharmacy_order'
  | 'stock_to_pharmacy'
  | 'prescription'
  | 'prescription_dispensing'
  | 'dispensing'
  | 'stock_transfer';

export interface Flag {
  id: number;
  rule_id: string;
  severity: Severity;
  evidence: Record<string, unknown>;
}

export interface FraudEvent {
  id: number;
  stream_type: StreamType;
  stream_id: number;
  fraud_score: string;
  max_severity: Severity;
  status: Status;
  reviewed_by: string | null;
  reviewed_at: string | null;
  created_at: string;
  flags: Flag[];
}

export interface FraudListResponse {
  count: number;
  items: FraudEvent[];
  has_next: boolean;
  next_cursor: string | null;
}

export interface FraudDetail extends FraudEvent {
  notes: string;
  stream_event: Record<string, unknown> | null;
}

export interface ReviewPayload {
  event_id: string;
  reviewed_by: string;
  notes: string;
}

export interface Filters {
  severity: Severity | '';
  status: Status | '';
  stream_type: StreamType | '';
}
