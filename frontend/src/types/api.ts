export interface HealthResponse {
  status: string;
  database_status: string;
  sqlite_path: string;
  sessions: string[];
  offline_mode: boolean;
}

export interface OverviewSnapshot {
  session_id: string;
  is_empty: boolean;
  total_commits: number;
  total_branches: number;
  active_branch: string;
  head_commit_short: string;
  head_commit_full: string;
  active_context_tokens: number;
  original_context_tokens: number | null;
  token_reduction_pct: number | null;
  preserved_anchor_count: number;
  distilled_summary_count: number;
  pruned_ephemera_count: number;
  commit_growth: Array<{ index: number; timestamp: string; commit_short: string; topic: string; total_tokens: number }>;
  memory_distribution: Record<string, number>;
  decision_distribution: Record<string, number>;
  branch_activity: Array<{ branch: string; commits: number; is_active: boolean }>;
  recent_commits: Array<{
    short_hash: string;
    commit_id: string;
    topic: string;
    timestamp: string;
    parents: number;
    parent_short: string;
    active_tokens: number;
  }>;
  recent_arbiter_decisions: Array<{
    timestamp: string;
    action: string;
    memory_class: string;
    topic: string;
    original_tokens: number;
    resulting_tokens: number;
    reason: string;
  }>;
  system_health: Record<string, string>;
  available_sessions?: string[];
  sqlite_path?: string;
}

export interface ContextCommit {
  commit_id: string;
  session_id: string;
  parent_commit_ids: string[];
  timestamp: string;
  topic: string;
  message: string;
  record_ids: string[];
  verbatim_anchor_ids: string[];
  distilled_summary_ids: string[];
  pruned_ephemera_ids: string[];
  arbiter_decision_ids: string[];
  token_stats: Record<string, number>;
  is_merge: boolean;
  merge_metadata?: Record<string, unknown>;
}

export interface DAGNodeView {
  commit: ContextCommit;
  x: number;
  y: number;
  lane_branch: string;
  color: string;
  is_head: boolean;
  branch_heads: string[];
  short_hash: string;
}

export interface DAGEdgeView {
  parent_id: string;
  child_id: string;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  is_merge_edge: boolean;
}

export interface BranchSummary {
  name: string;
  head_commit_id: string | null;
  head_short: string;
  commit_count: number;
  latest_timestamp: string;
  is_active: boolean;
  color: string;
}

export interface DAGSnapshot {
  session_id: string;
  active_branch: string;
  active_head_id: string | null;
  topics: string[];
  missing_parent_warnings: string[];
  branches: BranchSummary[];
  nodes: DAGNodeView[];
  edges: DAGEdgeView[];
  total_nodes: number;
}

export interface AnchorItem {
  rep_id: string;
  record_id: string;
  content: string;
  topic: string;
  commit_id: string;
  timestamp: string;
  preservation_reason: string;
  token_count: number;
  integrity_status: string;
}

export interface SummaryItem {
  rep_id: string;
  record_id: string;
  compressed_content: string;
  original_content: string | null;
  topic: string;
  commit_id: string;
  timestamp: string;
  token_count: number;
  is_milestone_extraction: boolean;
  source_content_hash: string;
}

export interface EphemeraItem {
  rep_id: string;
  record_id: string;
  topic: string;
  pruning_reason: string;
  original_tokens: number;
  commit_id: string;
  timestamp: string;
  storage_status: string;
}

export interface ArbiterItem {
  decision_id: string;
  record_id: string;
  action: string;
  assigned_class: string;
  original_content: string;
  reason: string;
  original_tokens: number;
  resulting_tokens: number;
  topic: string;
  timestamp: string;
  commit_id: string;
  representation_content: string | null;
}

export interface MemorySnapshot {
  session_id: string;
  active_branch: string;
  active_head_id: string | null;
  topics: string[];
  commits: ContextCommit[];
  anchors: AnchorItem[];
  summaries: SummaryItem[];
  ephemera: EphemeraItem[];
  decisions: ArbiterItem[];
}

export interface BranchDetail {
  name: string;
  head_commit_id: string | null;
  head_short: string;
  commit_count: number;
  latest_timestamp: string;
  is_active: boolean;
  ahead_of_main: number;
  behind_main: number;
}

export interface MergeConflict {
  conflict_id: string;
  conflict_type: string;
  topic: string;
  source_value: string;
  target_value: string;
  reason: string;
}

export interface ContextDiff {
  base_ref: string;
  target_ref: string;
  added_record_ids: string[];
  removed_record_ids: string[];
  modified_summaries: Array<Record<string, unknown>>;
  anchor_changes: Array<Record<string, unknown>>;
  classification_changes: Array<Record<string, unknown>>;
  decision_changes: Array<Record<string, unknown>>;
  token_delta: number;
}

export interface DemoScenarioMeta {
  id: string;
  title: string;
  description: string;
}

export interface DemoScenarioResult {
  scenario_id: string;
  title: string;
  session_id: string;
  original_tokens: number;
  active_tokens: number;
  reduction_pct: number;
  anchor_count: number;
  summary_count: number;
  pruned_count: number;
  reconstructed_context: string;
  highlights: Record<string, unknown>;
}

export interface AgentWorkflowStage {
  stage_number: number;
  title: string;
  input_records: string[];
  decisions: string[];
  commit_ids: string[];
  active_context: string;
  original_tokens: number;
  active_tokens: number;
  token_savings_pct: number;
}
