export interface Claim {
  id: string;
  insurer_id: string;
  policy_number: string;
  claimant_name: string;
  claimant_phone: string;
  claim_type: 'HEALTH' | 'MOTOR' | 'PROPERTY';
  status: 'SUBMITTED' | 'INGESTING' | 'EXTRACTED' | 'SCORED' | 'RECOMMENDED' | 'PENDING_REVIEW' | 'APPROVED' | 'REJECTED' | 'ESCALATED';
  claim_amount: number;
  approved_amount: number | null;
  fraud_score: number | null;
  reasoning_chain: string[];
  created_at: string;
  updated_at: string;
  retention_until: string;
}

export interface AuditEntry {
  id: string;
  claim_id: string;
  agent_name: string;
  action: string;
  reasoning_chain: string[];
  actor_id: string;
  actor_type: 'AGENT' | 'HUMAN' | 'HTTP_REQUEST';
  input_snapshot: Record<string, unknown>;
  output_snapshot: Record<string, unknown>;
  created_at: string;
}

export interface ReviewDecision {
  decision: 'APPROVED' | 'REJECTED' | 'ESCALATED';
  notes: string;
  adjudicator_id: string;
}
