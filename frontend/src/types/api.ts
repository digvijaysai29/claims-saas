export type ClaimType = "HEALTH" | "MOTOR" | "PROPERTY"

export type ClaimStatus =
  | "SUBMITTED"
  | "INGESTING"
  | "EXTRACTED"
  | "SCORED"
  | "RECOMMENDED"
  | "PENDING_REVIEW"
  | "APPROVED"
  | "STP_APPROVED"
  | "REJECTED"
  | "ESCALATED"

export type ActorType = "AGENT" | "HUMAN" | "HTTP_REQUEST"

export interface Claim {
  id: string
  insurer_id: string
  policy_number: string
  claimant_name: string
  claimant_phone: string
  claimant_email?: string
  claim_type: ClaimType
  status: ClaimStatus
  claim_amount: number
  approved_amount: number | null
  fraud_score: number | null
  reasoning_chain: string[]
  submitted_by: string
  created_at: string
  updated_at: string
  retention_until: string
}

export interface AuditEntry {
  id: string
  claim_id: string
  agent_name: string
  action: string
  reasoning_chain: string[]
  actor_id: string
  actor_type: ActorType
  input_snapshot: Record<string, unknown>
  output_snapshot: Record<string, unknown>
  created_at: string
}

export interface ReviewQueueItem {
  id: string
  claim_id: string
  assigned_to: string | null
  priority: number
  assigned_at: string | null
  deadline: string | null
  claim: Claim
}

export interface ReviewDecision {
  decision: "APPROVED" | "REJECTED" | "ESCALATED"
  notes?: string
  approved_amount?: number
  adjudicator_id?: string
}
