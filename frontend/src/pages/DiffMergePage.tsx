import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, GitCompareArrows, GitMerge } from 'lucide-react'
import { api } from '../services/api'
import { useAppContext } from '../hooks/useAppContext'
import {
  ConfirmDialog,
  ErrorState,
  LoadingState,
  StatusBadge,
  SurfaceCard,
} from '../components/UIPrimitives'

export function DiffMergePage() {
  const { sessionId, dbPath, pushToast } = useAppContext()
  const queryClient = useQueryClient()

  const [baseCommit, setBaseCommit] = useState('')
  const [targetCommit, setTargetCommit] = useState('')
  const [sourceBranch, setSourceBranch] = useState('')
  const [targetBranch, setTargetBranch] = useState('main')
  const [resolutions, setResolutions] = useState<Record<string, string>>({})
  const [mergeMessage, setMergeMessage] = useState('')
  const [confirmMergeOpen, setConfirmMergeOpen] = useState(false)

  const dagQuery = useQuery({
    queryKey: ['dag', sessionId, dbPath],
    queryFn: () => api.getCommitsDag({ sessionId: sessionId || undefined, dbPath: dbPath || undefined }),
  })

  const branchesQuery = useQuery({
    queryKey: ['branches', sessionId, dbPath],
    queryFn: () => api.getBranches(sessionId || undefined, dbPath || undefined),
  })

  const commitDiffQuery = useQuery({
    queryKey: ['commit-diff', baseCommit, targetCommit, dbPath],
    queryFn: () => api.diffCommits(baseCommit, targetCommit, dbPath || undefined),
    enabled: Boolean(baseCommit && targetCommit && baseCommit !== targetCommit),
  })

  const mergePreviewMutation = useMutation({
    mutationFn: () =>
      api.previewMerge(sourceBranch, targetBranch, sessionId || undefined, dbPath || undefined),
    onSuccess: (data) => {
      const defaults: Record<string, string> = {}
      for (const c of data.conflicts) {
        defaults[c.conflict_id] = 'keep_both'
      }
      setResolutions(defaults)
    },
    onError: (err: Error) => pushToast('error', err.message),
  })

  const mergeExecuteMutation = useMutation({
    mutationFn: () =>
      api.executeMerge(
        {
          source_branch: sourceBranch,
          target_branch: targetBranch,
          resolutions,
          message: mergeMessage || `Merge ${sourceBranch} into ${targetBranch}`,
        },
        sessionId || undefined,
        dbPath || undefined
      ),
    onSuccess: () => {
      pushToast('success', `Merged '${sourceBranch}' into '${targetBranch}'`)
      setConfirmMergeOpen(false)
      mergePreviewMutation.reset()
      queryClient.invalidateQueries({ queryKey: ['dag'] })
      queryClient.invalidateQueries({ queryKey: ['branches'] })
      queryClient.invalidateQueries({ queryKey: ['overview'] })
      queryClient.invalidateQueries({ queryKey: ['memory'] })
    },
    onError: (err: Error) => {
      setConfirmMergeOpen(false)
      pushToast('error', err.message)
    },
  })

  if (dagQuery.isLoading || branchesQuery.isLoading) {
    return <LoadingState label="Loading Diff & Merge Workspace..." />
  }
  if (dagQuery.error) return <ErrorState message={(dagQuery.error as Error).message} />

  const commits = dagQuery.data?.nodes ?? []
  const branches = branchesQuery.data?.branches ?? []
  const preview = mergePreviewMutation.data

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-textPrimary">Diff &amp; Merge Workspace</h1>
        <p className="text-xs text-textMuted">
          Inspect commit diffs and perform non-destructive two-parent merges with explicit conflict resolution
        </p>
      </div>

      {/* Commit Diff */}
      <SurfaceCard className="space-y-3">
        <div className="flex items-center gap-2">
          <GitCompareArrows className="h-4 w-4 text-accentBlue" />
          <h2 className="text-sm font-semibold text-textPrimary">Commit Diff</h2>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
          <select
            value={baseCommit}
            onChange={(e) => setBaseCommit(e.target.value)}
            className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 font-mono text-textPrimary"
          >
            <option value="">Select Base Commit...</option>
            {commits.map((n) => (
              <option key={n.commit.commit_id} value={n.commit.commit_id}>
                {n.short_hash} · {n.commit.topic}
              </option>
            ))}
          </select>
          <select
            value={targetCommit}
            onChange={(e) => setTargetCommit(e.target.value)}
            className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 font-mono text-textPrimary"
          >
            <option value="">Select Target Commit...</option>
            {commits.map((n) => (
              <option key={n.commit.commit_id} value={n.commit.commit_id}>
                {n.short_hash} · {n.commit.topic}
              </option>
            ))}
          </select>
        </div>

        {commitDiffQuery.data?.diff && (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 text-xs pt-2">
            <div className="rounded bg-canvas p-2.5">
              <div className="text-textMuted">Added Records</div>
              <div className="font-mono text-base text-accentGreen">
                +{commitDiffQuery.data.diff.added_record_ids.length}
              </div>
            </div>
            <div className="rounded bg-canvas p-2.5">
              <div className="text-textMuted">Removed Records</div>
              <div className="font-mono text-base text-accentRed">
                -{commitDiffQuery.data.diff.removed_record_ids.length}
              </div>
            </div>
            <div className="rounded bg-canvas p-2.5">
              <div className="text-textMuted">Anchor Changes</div>
              <div className="font-mono text-base text-accentAmber">
                {commitDiffQuery.data.diff.anchor_changes.length}
              </div>
            </div>
            <div className="rounded bg-canvas p-2.5">
              <div className="text-textMuted">Token Delta</div>
              <div className="font-mono text-base text-accentBlue">
                {commitDiffQuery.data.diff.token_delta >= 0 ? '+' : ''}
                {commitDiffQuery.data.diff.token_delta}
              </div>
            </div>
          </div>
        )}
      </SurfaceCard>

      {/* Merge Preview & Conflict Resolution */}
      <SurfaceCard className="space-y-4">
        <div className="flex items-center gap-2">
          <GitMerge className="h-4 w-4 text-accentPurple" />
          <h2 className="text-sm font-semibold text-textPrimary">Non-Destructive Branch Merge</h2>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <select
            value={sourceBranch}
            onChange={(e) => setSourceBranch(e.target.value)}
            className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-textPrimary"
          >
            <option value="">Source Branch...</option>
            {branches.map((b) => (
              <option key={b.name} value={b.name}>
                {b.name}
              </option>
            ))}
          </select>
          <span className="text-textMuted">→</span>
          <select
            value={targetBranch}
            onChange={(e) => setTargetBranch(e.target.value)}
            className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-textPrimary"
          >
            {branches.map((b) => (
              <option key={b.name} value={b.name}>
                {b.name}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={!sourceBranch || !targetBranch || sourceBranch === targetBranch}
            onClick={() => mergePreviewMutation.mutate()}
            className="rounded bg-accentBlue px-3 py-1.5 font-medium text-white hover:bg-accentBlue/90 disabled:opacity-50"
          >
            Preview Merge
          </button>
        </div>

        {preview && (
          <div className="space-y-3 border-t border-borderSubtle pt-3 text-xs">
            <div className="flex flex-wrap gap-2">
              <StatusBadge tone="blue">
                LCA: {preview.common_ancestor_id ? preview.common_ancestor_id.slice(0, 12) : 'None'}
              </StatusBadge>
              <StatusBadge tone={preview.conflicts.length > 0 ? 'amber' : 'green'}>
                {preview.conflicts.length} Conflicts Detected
              </StatusBadge>
            </div>

            {preview.conflicts.map((c) => (
              <div
                key={c.conflict_id}
                className="rounded-lg border border-accentAmber/40 bg-accentAmber/5 p-3 space-y-2"
              >
                <div className="flex items-center gap-2 font-medium text-accentAmber">
                  <AlertTriangle className="h-4 w-4" />
                  <span>
                    {c.conflict_type} · Topic: {c.topic}
                  </span>
                </div>
                <div className="text-textMuted">{c.reason}</div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <div className="rounded bg-canvas p-2">
                    <div className="text-[10px] uppercase text-textMuted">
                      Source ({preview.source_branch})
                    </div>
                    <div className="mt-1 text-textPrimary">{c.source_value}</div>
                  </div>
                  <div className="rounded bg-canvas p-2">
                    <div className="text-[10px] uppercase text-textMuted">
                      Target ({preview.target_branch})
                    </div>
                    <div className="mt-1 text-textPrimary">{c.target_value}</div>
                  </div>
                </div>
                <div>
                  <label className="mr-2 text-textMuted">Resolution:</label>
                  <select
                    value={resolutions[c.conflict_id] ?? 'keep_both'}
                    onChange={(e) =>
                      setResolutions((prev) => ({ ...prev, [c.conflict_id]: e.target.value }))
                    }
                    className="rounded border border-borderSubtle bg-canvas px-2 py-1 text-textPrimary"
                  >
                    <option value="keep_both">Keep Both (Preserve Anchors)</option>
                    <option value="keep_source">Prefer Source</option>
                    <option value="keep_target">Prefer Target</option>
                  </select>
                </div>
              </div>
            ))}

            <div className="flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={mergeMessage}
                onChange={(e) => setMergeMessage(e.target.value)}
                placeholder="Merge commit message..."
                className="flex-1 min-w-[220px] rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-textPrimary"
              />
              <button
                type="button"
                onClick={() => setConfirmMergeOpen(true)}
                className="rounded bg-accentPurple px-3 py-1.5 font-medium text-white hover:bg-accentPurple/90"
              >
                Execute Two-Parent Merge
              </button>
            </div>
          </div>
        )}
      </SurfaceCard>

      <ConfirmDialog
        open={confirmMergeOpen}
        title="Confirm Two-Parent Merge"
        description={`Create a non-destructive two-parent merge commit merging '${sourceBranch}' into '${targetBranch}'? Both branch histories will remain preserved.`}
        confirmLabel="Execute Merge"
        onConfirm={() => mergeExecuteMutation.mutate()}
        onCancel={() => setConfirmMergeOpen(false)}
      />
    </div>
  )
}
