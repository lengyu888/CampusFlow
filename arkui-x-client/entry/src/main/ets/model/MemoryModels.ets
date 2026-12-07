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
}
