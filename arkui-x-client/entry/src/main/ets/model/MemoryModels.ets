export interface MemoryItem {
  memory_id: string;
  key: string;
  value: string;
  status: string;
  source_excerpt: string;
  source_session_id: string | null;
  origin: string;
  updated_at: string;
  approval_status?: string;
  lifecycle_status?: string;
  review_at?: string | null;
  expires_at?: string | null;
}

export interface MemoryProposal {
  proposal_id: string;
  action: string;
  memory_id: string | null;
  key: string | null;
  before: string | null;
  after: string | null;
  reason: string;
  source_session_id: string;
  base_revision: number;
}

export interface MemorySnapshot { enabled: boolean; revision: number; items: MemoryItem[]; proposals?: MemoryProposal[]; }
export interface MemoryWriteOutcome {
  key: string | null; state: string; reason_code: string; memory_id?: string | null; proposal_id?: string | null;
  attempt?: boolean; action?: string;
}
export interface MemoryTurnReceipt { turn_id: string; state: string; revision: number; outcomes: MemoryWriteOutcome[]; updated_at: string; }
export interface MemoryGoalMergeGroup { memory_ids: string[]; items: MemoryItem[]; canonical_value: string; can_merge: boolean; reason_code: string; }
export interface MemoryGoalMergePreview { revision: number; groups: MemoryGoalMergeGroup[]; }
export interface MemoryGoalMergeOperation { operation_id: string; base_revision: number; memory_ids: string[]; keep_memory_id: string; }
export interface MemoryProposalDecision { operation_id: string; base_revision: number; decision: string; }

export interface MemoryOperation {
  operation_id: string;
  base_revision: number;
  action: string;
  enabled?: boolean;
  memory_id?: string;
  key?: string;
  value?: string;
}

export interface MemoryGateway {
  memories(): Promise<MemorySnapshot>;
  operateMemory(payload: MemoryOperation): Promise<MemorySnapshot>;
  resolveMemoryProposal(proposalId: string, payload: MemoryProposalDecision): Promise<MemorySnapshot>;
  memoryGoalMerges(): Promise<MemoryGoalMergePreview>;
  mergeMemoryGoals(payload: MemoryGoalMergeOperation): Promise<MemorySnapshot>;
}
