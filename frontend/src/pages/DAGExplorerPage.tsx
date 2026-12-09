import React, { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Background,
  Controls,
  Edge,
  Handle,
  MarkerType,
  MiniMap,
  Node,
  NodeProps,
  Position,
  ReactFlow,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import {
  ArrowUpRight,
  Copy,
  GitBranch,
  GitCommitHorizontal,
  GitMerge,
  RotateCcw,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { api } from '../services/api'
import { useAppContext } from '../hooks/useAppContext'
import type { DAGNodeView } from '../types/api'
import {
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
  SurfaceCard,
} from '../components/UIPrimitives'

interface CommitNodeData extends Record<string, unknown> {
  view: DAGNodeView
  selected: boolean
  highlighted: boolean
  dimmed: boolean
}

const CommitNode = React.memo(function CommitNode({ data }: NodeProps<Node<CommitNodeData>>) {
  const { view, selected, highlighted, dimmed } = data
  const c = view.commit
  return (
    <div
      className={`min-w-[190px] rounded-lg border px-3 py-2 text-xs transition-all ${
        selected
          ? 'border-accentBlue bg-elevated ring-2 ring-accentBlue/40'
          : highlighted
          ? 'border-accentPurple bg-elevated'
          : 'border-borderSubtle bg-surface'
      } ${dimmed ? 'opacity-35' : 'opacity-100'}`}
      style={{ borderLeftWidth: 4, borderLeftColor: view.color }}
    >
      <Handle type="target" position={Position.Left} className="!bg-borderSubtle" />
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono font-semibold text-textPrimary">{view.short_hash}</span>
        <div className="flex items-center gap-1">
          {c.is_merge && (
            <span title="Merge commit" className="text-accentAmber">
              <GitMerge className="h-3.5 w-3.5" />
            </span>
          )}
          {view.is_head && (
            <span className="rounded bg-accentBlue px-1.5 py-0.5 text-[10px] font-bold text-white">
              HEAD
            </span>
          )}
        </div>
      </div>
      <div className="mt-1 truncate font-medium text-textPrimary">{c.topic}</div>
      <div className="mt-1 flex items-center justify-between text-[10px] text-textMuted">
        <span className="truncate">{view.lane_branch}</span>
        <span className="font-mono">{c.token_stats?.active_tokens ?? 0} tok</span>
      </div>
      {view.branch_heads.length > 0 && (
        <div className="mt-1.5 flex flex-wrap gap-1">
          {view.branch_heads.map((bh) => (
            <span
              key={bh}
              className="rounded border border-accentPurple/40 bg-accentPurple/15 px-1.5 py-0.2 text-[10px] text-accentPurple"
            >
              {bh}
            </span>
          ))}
        </div>
      )}
      <Handle type="source" position={Position.Right} className="!bg-borderSubtle" />
    </div>
  )
})

const nodeTypes = { commitNode: CommitNode }

export function DAGExplorerPage() {
  const { sessionId, dbPath, globalSearch, pushToast } = useAppContext()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const [branchFilter, setBranchFilter] = useState('All')
  const [topicFilter, setTopicFilter] = useState('All')
  const [hashQuery, setHashQuery] = useState('')
  const [selectedCommitId, setSelectedCommitId] = useState<string | null>(null)

  const effectiveSearch = hashQuery || globalSearch

  const dagQuery = useQuery({
    queryKey: ['dag', sessionId, dbPath, branchFilter, topicFilter, effectiveSearch],
    queryFn: () =>
      api.getCommitsDag({
        sessionId: sessionId || undefined,
        dbPath: dbPath || undefined,
        branch: branchFilter,
        topic: topicFilter,
        hashQuery: effectiveSearch,
      }),
  })

  const activeCommitId = selectedCommitId ?? dagQuery.data?.active_head_id ?? null

  const detailQuery = useQuery({
    queryKey: ['commit-detail', activeCommitId, sessionId, dbPath],
    queryFn: () =>
      api.getCommitDetail(activeCommitId!, sessionId || undefined, dbPath || undefined),
    enabled: Boolean(activeCommitId),
  })

  const switchMutation = useMutation({
    mutationFn: (branchName: string) =>
      api.switchBranch(branchName, sessionId || undefined, dbPath || undefined),
    onSuccess: (res) => {
      pushToast('success', res.message)
      queryClient.invalidateQueries({ queryKey: ['dag'] })
      queryClient.invalidateQueries({ queryKey: ['overview'] })
      queryClient.invalidateQueries({ queryKey: ['branches'] })
    },
    onError: (err: Error) => pushToast('error', err.message),
  })

  const highlightSet = useMemo(() => {
    const s = new Set<string>()
    if (activeCommitId) s.add(activeCommitId)
    for (const a of detailQuery.data?.ancestors ?? []) s.add(a)
    for (const d of detailQuery.data?.descendants ?? []) s.add(d)
    return s
  }, [activeCommitId, detailQuery.data])

  const rfNodes: Node<CommitNodeData>[] = useMemo(() => {
    const raw = dagQuery.data?.nodes ?? []
    return raw.map((n) => ({
      id: n.commit.commit_id,
      type: 'commitNode',
      position: { x: n.x * 250, y: n.y * 125 },
      data: {
        view: n,
        selected: n.commit.commit_id === activeCommitId,
        highlighted: highlightSet.has(n.commit.commit_id),
        dimmed: Boolean(activeCommitId && highlightSet.size > 0 && !highlightSet.has(n.commit.commit_id)),
      },
    }))
  }, [dagQuery.data, activeCommitId, highlightSet])

  const rfEdges: Edge[] = useMemo(() => {
    const raw = dagQuery.data?.edges ?? []
    return raw.map((e, idx) => ({
      id: `${e.parent_id}-${e.child_id}-${idx}`,
      source: e.parent_id,
      target: e.child_id,
      animated: e.is_merge_edge,
      style: {
        stroke: e.is_merge_edge ? '#F59E0B' : '#484F58',
        strokeWidth: e.is_merge_edge ? 2.2 : 1.6,
        strokeDasharray: e.is_merge_edge ? '5 3' : undefined,
      },
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: e.is_merge_edge ? '#F59E0B' : '#484F58',
      },
    }))
  }, [dagQuery.data])

  if (dagQuery.isLoading) return <LoadingState label="Loading Semantic Commit DAG..." />
  if (dagQuery.error) return <ErrorState message={(dagQuery.error as Error).message} />

  const snap = dagQuery.data
  if (!snap || snap.total_nodes === 0) {
    return (
      <div className="space-y-4">
        <h1 className="text-xl font-semibold text-textPrimary">Interactive DAG Explorer</h1>
        <EmptyState
          title="Empty Commit DAG"
          description="No commits exist for this session yet. Run a scenario in Demo Center to populate a multi-branch DAG."
        />
      </div>
    )
  }

  const selectedNode = detailQuery.data?.node

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-textPrimary">Interactive DAG Explorer</h1>
          <p className="text-xs text-textMuted">
            {snap.total_nodes} immutable SHA-256 commits · {snap.branches.length} branches
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={branchFilter}
            onChange={(e) => setBranchFilter(e.target.value)}
            className="rounded border border-borderSubtle bg-surface px-2.5 py-1.5 text-xs text-textPrimary"
          >
            <option value="All">All Branches</option>
            {snap.branches.map((b) => (
              <option key={b.name} value={b.name}>
                {b.name} ({b.commit_count})
              </option>
            ))}
          </select>
          <select
            value={topicFilter}
            onChange={(e) => setTopicFilter(e.target.value)}
            className="rounded border border-borderSubtle bg-surface px-2.5 py-1.5 text-xs text-textPrimary"
          >
            <option value="All">All Topics</option>
            {snap.topics.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <input
            type="text"
            value={hashQuery}
            onChange={(e) => setHashQuery(e.target.value)}
            placeholder="Search commit hash..."
            className="rounded border border-borderSubtle bg-surface px-2.5 py-1.5 font-mono text-xs text-textPrimary"
          />
          <button
            type="button"
            onClick={() => {
              setBranchFilter('All')
              setTopicFilter('All')
              setHashQuery('')
              setSelectedCommitId(snap.active_head_id)
            }}
            className="inline-flex items-center gap-1 rounded border border-borderSubtle bg-elevated px-2.5 py-1.5 text-xs text-textPrimary hover:bg-borderSubtle/40"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Jump to HEAD
          </button>
        </div>
      </div>

      {/* Main Split: React Flow Canvas + Commit Inspector */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <div className="h-[560px] rounded-lg border border-borderSubtle bg-canvas xl:col-span-2">
          <ReactFlow
            nodes={rfNodes}
            edges={rfEdges}
            nodeTypes={nodeTypes}
            onNodeClick={(_evt, node) => setSelectedCommitId(node.id)}
            fitView
            minZoom={0.2}
            maxZoom={2}
          >
            <Background color="#30363D" gap={20} />
            <Controls />
            <MiniMap
              nodeColor={(n) => ((n.data as CommitNodeData)?.view?.color ?? '#3B82F6')}
              maskColor="rgba(13, 17, 23, 0.75)"
            />
          </ReactFlow>
        </div>

        <SurfaceCard className="space-y-4 overflow-y-auto max-h-[560px]">
          <div className="flex items-center justify-between border-b border-borderSubtle pb-2.5">
            <div className="flex items-center gap-2">
              <GitCommitHorizontal className="h-4 w-4 text-accentBlue" />
              <h2 className="text-sm font-semibold text-textPrimary">Commit Inspector</h2>
            </div>
            {selectedNode?.commit.is_merge && (
              <StatusBadge tone="amber">Merge Commit</StatusBadge>
            )}
          </div>

          {!selectedNode ? (
            <p className="text-xs text-textMuted">Select a commit node in the DAG to inspect.</p>
          ) : (
            <div className="space-y-3 text-xs">
              <div>
                <div className="text-[11px] uppercase text-textMuted">SHA-256 Commit ID</div>
                <div className="mt-1 flex items-center justify-between gap-2 rounded bg-canvas px-2.5 py-1.5 font-mono text-[11px] text-accentBlue break-all">
                  <span>{selectedNode.commit.commit_id}</span>
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard?.writeText(selectedNode.commit.commit_id)
                      pushToast('info', 'Copied commit SHA-256 hash')
                    }}
                    className="shrink-0 text-textMuted hover:text-textPrimary"
                    title="Copy commit hash"
                  >
                    <Copy className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div className="rounded bg-canvas p-2">
                  <div className="text-[10px] uppercase text-textMuted">Topic</div>
                  <div className="mt-0.5 font-medium text-textPrimary">{selectedNode.commit.topic}</div>
                </div>
                <div className="rounded bg-canvas p-2">
                  <div className="text-[10px] uppercase text-textMuted">Branch Lane</div>
                  <div className="mt-0.5 font-mono text-accentPurple">{selectedNode.lane_branch}</div>
                </div>
                <div className="rounded bg-canvas p-2">
                  <div className="text-[10px] uppercase text-textMuted">Timestamp</div>
                  <div className="mt-0.5 font-mono text-[11px] text-textPrimary">
                    {selectedNode.commit.timestamp.slice(0, 19).replace('T', ' ')}
                  </div>
                </div>
                <div className="rounded bg-canvas p-2">
                  <div className="text-[10px] uppercase text-textMuted">Active Tokens</div>
                  <div className="mt-0.5 font-mono text-textPrimary">
                    {selectedNode.commit.token_stats?.active_tokens ?? 0}
                  </div>
                </div>
              </div>

              <div>
                <div className="text-[11px] uppercase text-textMuted">Commit Message</div>
                <div className="mt-1 rounded bg-canvas p-2 text-textPrimary">
                  {selectedNode.commit.message || 'Auto-committed context update'}
                </div>
              </div>

              <div>
                <div className="text-[11px] uppercase text-textMuted">
                  Parent Commits ({(selectedNode.commit.parent_commit_ids ?? []).length})
                </div>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  {(selectedNode.commit.parent_commit_ids ?? []).length === 0 ? (
                    <span className="text-textMuted">Root commit (no parents)</span>
                  ) : (
                    (selectedNode.commit.parent_commit_ids ?? []).map((pid) => (
                      <button
                        key={pid}
                        type="button"
                        onClick={() => setSelectedCommitId(pid)}
                        className="inline-flex items-center gap-1 rounded border border-borderSubtle bg-elevated px-2 py-1 font-mono text-[11px] text-accentBlue hover:border-accentBlue"
                      >
                        <ArrowUpRight className="h-3 w-3" />
                        {pid.slice(0, 12)}
                      </button>
                    ))
                  )}
                </div>
              </div>

              <div>
                <div className="text-[11px] uppercase text-textMuted">Memory References</div>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  <StatusBadge tone="green">
                    {(selectedNode.commit.verbatim_anchor_ids ?? []).length} Anchors
                  </StatusBadge>
                  <StatusBadge tone="purple">
                    {(selectedNode.commit.distilled_summary_ids ?? []).length} Summaries
                  </StatusBadge>
                  <StatusBadge tone="red">
                    {(selectedNode.commit.pruned_ephemera_ids ?? []).length} Ephemera
                  </StatusBadge>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 pt-2 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => navigate('/memory')}
                  className="rounded bg-accentBlue px-2.5 py-1.5 text-xs font-medium text-white hover:bg-accentBlue/90"
                >
                  Inspect Memory
                </button>
                {selectedNode.lane_branch !== snap.active_branch && (
                  <button
                    type="button"
                    onClick={() => switchMutation.mutate(selectedNode.lane_branch)}
                    className="inline-flex items-center gap-1 rounded border border-accentPurple/40 bg-accentPurple/15 px-2.5 py-1.5 text-xs font-medium text-accentPurple hover:bg-accentPurple/25"
                  >
                    <GitBranch className="h-3.5 w-3.5" />
                    Switch to {selectedNode.lane_branch}
                  </button>
                )}
              </div>
            </div>
          )}
        </SurfaceCard>
      </div>
    </div>
  )
}
