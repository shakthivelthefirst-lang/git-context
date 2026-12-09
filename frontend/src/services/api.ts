import type {
  AgentWorkflowStage,
  BranchDetail,
  ContextDiff,
  DAGSnapshot,
  DemoScenarioMeta,
  DemoScenarioResult,
  HealthResponse,
  MemorySnapshot,
  MergeConflict,
  OverviewSnapshot,
} from '../types/api'

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

function buildQuery(params: Record<string, string | number | undefined | null>): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      sp.set(k, String(v))
    }
  }
  const q = sp.toString()
  return q ? `?${q}` : ''
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = await res.json()
      if (body?.detail) detail = String(body.detail)
    } catch {
      // ignore json parse error
    }
    throw new ApiError(detail, res.status)
  }
  return (await res.json()) as T
}

export const api = {
  getHealth: (dbPath?: string) =>
    request<HealthResponse>(`/api/health${buildQuery({ db_path: dbPath })}`),

  getOverview: (sessionId?: string, dbPath?: string) =>
    request<OverviewSnapshot>(`/api/overview${buildQuery({ session_id: sessionId, db_path: dbPath })}`),

  getCommitsDag: (params: {
    sessionId?: string
    dbPath?: string
    branch?: string
    topic?: string
    hashQuery?: string
    dateStart?: string
    dateEnd?: string
  }) =>
    request<DAGSnapshot>(
      `/api/commits${buildQuery({
        session_id: params.sessionId,
        db_path: params.dbPath,
        branch: params.branch,
        topic: params.topic,
        hash_query: params.hashQuery,
        date_start: params.dateStart,
        date_end: params.dateEnd,
      })}`
    ),

  getCommitDetail: (commitId: string, sessionId?: string, dbPath?: string) =>
    request<{
      node: DAGSnapshot['nodes'][number]
      ancestors: string[]
      descendants: string[]
      reconstructed_context: Record<string, unknown>
    }>(`/api/commits/${encodeURIComponent(commitId)}${buildQuery({ session_id: sessionId, db_path: dbPath })}`),

  getBranches: (sessionId?: string, dbPath?: string) =>
    request<{ session_id: string; branches: BranchDetail[] }>(
      `/api/branches${buildQuery({ session_id: sessionId, db_path: dbPath })}`
    ),

  createBranch: (
    payload: { branch_name: string; from_commit_id?: string | null },
    sessionId?: string,
    dbPath?: string
  ) =>
    request<{ branch: Record<string, unknown>; message: string }>(
      `/api/branches${buildQuery({ session_id: sessionId, db_path: dbPath })}`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  previewSwitchBranch: (targetBranch: string, sessionId?: string, dbPath?: string) =>
    request<Record<string, unknown>>(
      `/api/branches/switch-preview${buildQuery({
        target_branch: targetBranch,
        session_id: sessionId,
        db_path: dbPath,
      })}`
    ),

  switchBranch: (branchName: string, sessionId?: string, dbPath?: string) =>
    request<{ pointer: Record<string, unknown>; message: string }>(
      `/api/branches/switch${buildQuery({ session_id: sessionId, db_path: dbPath })}`,
      { method: 'POST', body: JSON.stringify({ branch_name: branchName }) }
    ),

  getMemory: (params: {
    sessionId?: string
    dbPath?: string
    query?: string
    topic?: string
    commitId?: string
    action?: string
  }) =>
    request<MemorySnapshot>(
      `/api/memory${buildQuery({
        session_id: params.sessionId,
        db_path: params.dbPath,
        query: params.query,
        topic: params.topic,
        commit_id: params.commitId,
        action: params.action,
      })}`
    ),

  reconstructMemory: (commitId: string, sessionId?: string, dbPath?: string) =>
    request<Record<string, unknown>>(
      `/api/memory/reconstruct${buildQuery({ commit_id: commitId, session_id: sessionId, db_path: dbPath })}`
    ),

  diffCommits: (baseCommitId: string, targetCommitId: string, dbPath?: string) =>
    request<{ diff: ContextDiff }>(
      `/api/diff/commits${buildQuery({
        base_commit_id: baseCommitId,
        target_commit_id: targetCommitId,
        db_path: dbPath,
      })}`
    ),

  diffBranches: (branchA: string, branchB: string, sessionId?: string, dbPath?: string) =>
    request<{
      branch_a: string
      branch_b: string
      common_ancestor_id: string | null
      unique_to_a: string[]
      unique_to_b: string[]
      diff: ContextDiff | null
    }>(
      `/api/diff/branches${buildQuery({
        branch_a: branchA,
        branch_b: branchB,
        session_id: sessionId,
        db_path: dbPath,
      })}`
    ),

  previewMerge: (sourceBranch: string, targetBranch: string, sessionId?: string, dbPath?: string) =>
    request<{
      source_branch: string
      target_branch: string
      source_head_id: string
      target_head_id: string
      common_ancestor_id: string | null
      diff: ContextDiff | null
      conflicts: MergeConflict[]
    }>(`/api/merge/preview${buildQuery({ session_id: sessionId, db_path: dbPath })}`, {
      method: 'POST',
      body: JSON.stringify({ source_branch: sourceBranch, target_branch: targetBranch }),
    }),

  executeMerge: (
    payload: {
      source_branch: string
      target_branch: string
      resolutions: Record<string, string>
      message: string
    },
    sessionId?: string,
    dbPath?: string
  ) =>
    request<{ result: Record<string, unknown> }>(
      `/api/merge/execute${buildQuery({ session_id: sessionId, db_path: dbPath })}`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  previewRollback: (targetCommitId: string, sessionId?: string, dbPath?: string) =>
    request<Record<string, unknown>>(
      `/api/rollback/preview${buildQuery({ session_id: sessionId, db_path: dbPath })}`,
      { method: 'POST', body: JSON.stringify({ target_commit_id: targetCommitId }) }
    ),

  executeRollback: (
    payload: { target_commit_id: string; new_branch_name?: string | null },
    sessionId?: string,
    dbPath?: string
  ) =>
    request<{ pointer: Record<string, unknown>; message: string }>(
      `/api/rollback/execute${buildQuery({ session_id: sessionId, db_path: dbPath })}`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  getBenchmarks: () => request<Record<string, unknown>>('/api/benchmarks'),

  getMetrics: (sessionId?: string, dbPath?: string) =>
    request<Record<string, unknown>>(
      `/api/metrics${buildQuery({ session_id: sessionId, db_path: dbPath })}`
    ),

  runLocalBenchmark: (numCommits: number) =>
    request<{ num_commits: number; results: Record<string, number> }>(
      '/api/metrics/benchmark-local',
      { method: 'POST', body: JSON.stringify({ num_commits: numCommits }) }
    ),

  getDemoStatus: () =>
    request<{
      demo_db_path: string
      initialized: boolean
      offline_capable: boolean
      scenarios: DemoScenarioMeta[]
    }>('/api/demo/status'),

  runDemo: (scenarioId: string) =>
    request<
      | { kind: 'scenario'; demo_db_path: string; result: DemoScenarioResult }
      | { kind: 'agent_workflow'; demo_db_path: string; stages: AgentWorkflowStage[] }
    >('/api/demo/run', { method: 'POST', body: JSON.stringify({ scenario_id: scenarioId }) }),

  resetDemo: () =>
    request<{ status: string; demo_db_path: string; message: string }>('/api/demo/reset', {
      method: 'POST',
    }),

  getSettings: (dbPath?: string) =>
    request<Record<string, unknown>>(`/api/settings${buildQuery({ db_path: dbPath })}`),
}
