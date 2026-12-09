import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { GitBranch, History, Plus, RotateCcw } from 'lucide-react'
import { api } from '../services/api'
import { useAppContext } from '../hooks/useAppContext'
import {
  ConfirmDialog,
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
  SurfaceCard,
} from '../components/UIPrimitives'

export function BranchManagerPage() {
  const { sessionId, dbPath, pushToast } = useAppContext()
  const queryClient = useQueryClient()

  const [newBranchName, setNewBranchName] = useState('')
  const [fromCommitId, setFromCommitId] = useState('')
  const [confirmSwitchTarget, setConfirmSwitchTarget] = useState<string | null>(null)
  const [rollbackCommitId, setRollbackCommitId] = useState('')
  const [confirmRollbackOpen, setConfirmRollbackOpen] = useState(false)

  const branchesQuery = useQuery({
    queryKey: ['branches', sessionId, dbPath],
    queryFn: () => api.getBranches(sessionId || undefined, dbPath || undefined),
  })

  const dagQuery = useQuery({
    queryKey: ['dag', sessionId, dbPath],
    queryFn: () => api.getCommitsDag({ sessionId: sessionId || undefined, dbPath: dbPath || undefined }),
  })

  const rollbackPreviewQuery = useQuery({
    queryKey: ['rollback-preview', rollbackCommitId, sessionId, dbPath],
    queryFn: () =>
      api.previewRollback(rollbackCommitId, sessionId || undefined, dbPath || undefined),
    enabled: Boolean(rollbackCommitId),
  })

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['branches'] })
    queryClient.invalidateQueries({ queryKey: ['dag'] })
    queryClient.invalidateQueries({ queryKey: ['overview'] })
    queryClient.invalidateQueries({ queryKey: ['memory'] })
  }

  const createMutation = useMutation({
    mutationFn: () =>
      api.createBranch(
        { branch_name: newBranchName.trim(), from_commit_id: fromCommitId || null },
        sessionId || undefined,
        dbPath || undefined
      ),
    onSuccess: (res) => {
      pushToast('success', res.message)
      setNewBranchName('')
      invalidateAll()
    },
    onError: (err: Error) => pushToast('error', err.message),
  })

  const switchMutation = useMutation({
    mutationFn: (target: string) =>
      api.switchBranch(target, sessionId || undefined, dbPath || undefined),
    onSuccess: (res) => {
      pushToast('success', res.message)
      setConfirmSwitchTarget(null)
      invalidateAll()
    },
    onError: (err: Error) => {
      setConfirmSwitchTarget(null)
      pushToast('error', err.message)
    },
  })

  const rollbackMutation = useMutation({
    mutationFn: () =>
      api.executeRollback(
        { target_commit_id: rollbackCommitId },
        sessionId || undefined,
        dbPath || undefined
      ),
    onSuccess: (res) => {
      pushToast('success', res.message)
      setConfirmRollbackOpen(false)
      invalidateAll()
    },
    onError: (err: Error) => {
      setConfirmRollbackOpen(false)
      pushToast('error', err.message)
    },
  })

  if (branchesQuery.isLoading) return <LoadingState label="Loading Branches..." />
  if (branchesQuery.error) return <ErrorState message={(branchesQuery.error as Error).message} />

  const branches = branchesQuery.data?.branches ?? []
  const commits = dagQuery.data?.nodes ?? []

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-textPrimary">Branch Manager &amp; Rollback</h1>
        <p className="text-xs text-textMuted">
          Create branches from any historical commit, switch active context, or roll back non-destructively
        </p>
      </div>

      {/* Branch Overview */}
      <SurfaceCard>
        <h2 className="mb-3 text-sm font-semibold text-textPrimary">Branches</h2>
        {branches.length === 0 ? (
          <EmptyState
            title="No Branches Found"
            description="Run a Demo Center scenario or ingest records to initialize the main branch."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-borderSubtle text-textMuted">
                <tr>
                  <th className="py-2 pr-3">Branch</th>
                  <th className="py-2 pr-3">HEAD</th>
                  <th className="py-2 pr-3">Commits</th>
                  <th className="py-2 pr-3">Ahead / Behind main</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle/60">
                {branches.map((b) => (
                  <tr key={b.name} className="hover:bg-elevated/50">
                    <td className="py-2.5 pr-3 font-medium">
                      <span className="inline-flex items-center gap-1.5">
                        <GitBranch className="h-3.5 w-3.5 text-accentPurple" />
                        {b.name}
                        {b.is_active && <StatusBadge tone="green">ACTIVE</StatusBadge>}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-accentBlue">{b.head_short}</td>
                    <td className="py-2.5 pr-3 font-mono">{b.commit_count}</td>
                    <td className="py-2.5 pr-3 font-mono text-textMuted">
                      +{b.ahead_of_main} / -{b.behind_main}
                    </td>
                    <td className="py-2.5">
                      {!b.is_active && (
                        <button
                          type="button"
                          onClick={() => setConfirmSwitchTarget(b.name)}
                          className="rounded border border-accentBlue/40 bg-accentBlue/15 px-2.5 py-1 text-xs font-medium text-accentBlue hover:bg-accentBlue/25"
                        >
                          Switch
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SurfaceCard>

      {/* Create Branch + Non-Destructive Rollback */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <SurfaceCard className="space-y-3">
          <div className="flex items-center gap-2">
            <Plus className="h-4 w-4 text-accentBlue" />
            <h2 className="text-sm font-semibold text-textPrimary">Create New Branch</h2>
          </div>
          <div className="space-y-2.5 text-xs">
            <div>
              <label className="mb-1 block text-textMuted">Branch Name</label>
              <input
                type="text"
                value={newBranchName}
                onChange={(e) => setNewBranchName(e.target.value)}
                placeholder="e.g. feature/auth-refactor"
                className="w-full rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-textPrimary"
              />
            </div>
            <div>
              <label className="mb-1 block text-textMuted">Starting Commit (optional)</label>
              <select
                value={fromCommitId}
                onChange={(e) => setFromCommitId(e.target.value)}
                className="w-full rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 font-mono text-textPrimary"
              >
                <option value="">Current HEAD</option>
                {commits.map((n) => (
                  <option key={n.commit.commit_id} value={n.commit.commit_id}>
                    {n.short_hash} · {n.commit.topic}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              disabled={!newBranchName.trim() || createMutation.isPending}
              onClick={() => createMutation.mutate()}
              className="rounded bg-accentBlue px-3 py-1.5 font-medium text-white hover:bg-accentBlue/90 disabled:opacity-50"
            >
              Create Branch
            </button>
          </div>
        </SurfaceCard>

        <SurfaceCard className="space-y-3">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-accentAmber" />
            <h2 className="text-sm font-semibold text-textPrimary">
              Non-Destructive Rollback
            </h2>
          </div>
          <div className="space-y-2.5 text-xs">
            <div>
              <label className="mb-1 block text-textMuted">Target Historical Commit</label>
              <select
                value={rollbackCommitId}
                onChange={(e) => setRollbackCommitId(e.target.value)}
                className="w-full rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 font-mono text-textPrimary"
              >
                <option value="">Select commit...</option>
                {commits.map((n) => (
                  <option key={n.commit.commit_id} value={n.commit.commit_id}>
                    {n.short_hash} · {n.commit.topic} ({n.lane_branch})
                  </option>
                ))}
              </select>
            </div>

            {rollbackPreviewQuery.data && (
              <div className="rounded border border-borderSubtle bg-canvas p-2.5 space-y-1">
                <div>
                  Current Tokens:{' '}
                  <span className="font-mono">
                    {String(rollbackPreviewQuery.data.current_active_tokens ?? 0)}
                  </span>{' '}
                  → Historical:{' '}
                  <span className="font-mono text-accentGreen">
                    {String(rollbackPreviewQuery.data.historical_active_tokens ?? 0)}
                  </span>
                </div>
                <div className="text-[11px] text-textMuted">
                  Moves active pointer only; newer commits remain preserved in the DAG.
                </div>
              </div>
            )}

            <button
              type="button"
              disabled={!rollbackCommitId || rollbackMutation.isPending}
              onClick={() => setConfirmRollbackOpen(true)}
              className="inline-flex items-center gap-1.5 rounded bg-accentAmber px-3 py-1.5 font-medium text-black hover:bg-accentAmber/90 disabled:opacity-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Preview &amp; Rollback
            </button>
          </div>
        </SurfaceCard>
      </div>

      <ConfirmDialog
        open={Boolean(confirmSwitchTarget)}
        title="Confirm Branch Switch"
        description={`Switch active context pointer to branch '${confirmSwitchTarget}'? No commits or history will be modified.`}
        confirmLabel="Switch Branch"
        onConfirm={() => confirmSwitchTarget && switchMutation.mutate(confirmSwitchTarget)}
        onCancel={() => setConfirmSwitchTarget(null)}
      />

      <ConfirmDialog
        open={confirmRollbackOpen}
        title="Confirm Non-Destructive Rollback"
        description={`Move active HEAD pointer to commit ${rollbackCommitId.slice(
          0,
          12
        )}? Newer commits will remain preserved in immutable history.`}
        confirmLabel="Execute Rollback"
        danger
        onConfirm={() => rollbackMutation.mutate()}
        onCancel={() => setConfirmRollbackOpen(false)}
      />
    </div>
  )
}
