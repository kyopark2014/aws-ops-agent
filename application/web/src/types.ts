export interface ChatSummary {
  executionId: string;
  createdAt: string;
  updatedAt?: string;
  summary?: string;
  archiveStatus?: "ACTIVE" | "ARCHIVED";
}

export interface JournalRecord {
  recordId: string;
  recordType: string;
  createdAt: string;
  content: unknown;
  userReference?: unknown;
}

export interface Status {
  configured: boolean;
  agentSpaceId?: string;
  region: string;
  detail?: string;
}

export interface Approval {
  toolUseId?: string;
  interruptId?: string;
  approvalId?: string;
  action?: "APPROVED" | "REJECTED";
}

/** One tool action the agent ran while answering (e.g. "ECS 서비스 실행/원하는 태스크 수 확인"). */
export interface Step {
  kind: "skill" | "tool";
  label: string;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  text: string;
  steps?: Step[];
  thinking?: string;
  title?: string;
  error?: string;
  usage?: { inputTokens?: number; outputTokens?: number };
  approval?: Approval;
  pending?: boolean;
}

/** One server-sent event relayed from the Ops Agent event stream. */
export interface StreamEvent {
  event: string;
  data: Record<string, unknown>;
}
