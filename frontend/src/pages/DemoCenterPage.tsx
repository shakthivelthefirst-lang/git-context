import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Play, RotateCcw } from 'lucide-react'
import { api } from '../services/api'
import { useAppContext } from '../hooks/useAppContext'
import type { AgentWorkflowStage, DemoScenarioResult } from '../types/api'
import {
  ErrorState,
  LoadingState,
  MetricTile,
  StatusBadge,
  SurfaceCard,
} from '../components/UIPrimitives'

export function DemoCenterPage() {
  const { pushToast, setDbPath, setSessionId } = useAppContext()
  const queryClient = useQueryClient()
  const [scenarioResult, setScenarioResult] = useState<DemoScenarioResult | null>(null)
  const [workflowStages, setWorkflowStages] = useState<AgentWorkflowStage[] | null>(null)

  const statusQuery = useQuery({
    queryKey: ['demo-status'],
    queryFn: api.getDemoStatus,
  })

  const runMutation = useMutation({
    mutationFn: (scenarioId: string) => api.runDemo(scenarioId),
    onSuccess: (data) => {
      if (data.kind === 'scenario') {
        setScenarioResult(data.result)
        setWorkflowStages(null)
        setDbPath(data.demo_db_path)
        setSessionId(data.result.session_id)
        pushToast('success', `Executed ${data.result.title}`)
      } else {
        setWorkflowStages(data.stages)
        setScenarioResult(null)
        setDbPath(data.demo_db_path)
        pushToast('success', 'Executed 5-Session TaskFlow AI Agent Workflow')
      }
      queryClient.invalidateQueries({ queryKey: ['demo-status'] })
      queryClient.invalidateQueries({ queryKey: ['health'] })
      queryClient.invalidateQueries({ queryKey: ['overview'] })
      queryClient.invalidateQueries({ queryKey: ['dag'] })
      queryClient.invalidateQueries({ queryKey: ['memory'] })
      queryClient.invalidateQueries({ queryKey: ['branches'] })
    },
    onError: (err: Error) => pushToast('error', err.message),
  })

  const resetMutation = useMutation({
    mutationFn: api.resetDemo,
    onSuccess: (data) => {
      setScenarioResult(null)
      setWorkflowStages(null)
      setDbPath('')
      setSessionId('')
      pushToast('info', data.message)
      queryClient.invalidateQueries({ queryKey: ['demo-status'] })
      queryClient.invalidateQueries({ queryKey: ['health'] })
      queryClient.invalidateQueries({ queryKey: ['overview'] })
      queryClient.invalidateQueries({ queryKey: ['dag'] })
      queryClient.invalidateQueries({ queryKey: ['memory'] })
      queryClient.invalidateQueries({ queryKey: ['branches'] })
    },
    onError: (err: Error) => pushToast('error', err.message),
  })

  if (statusQuery.isLoading) return <LoadingState label="Loading Demo Center..." />
  if (statusQuery.error) return <ErrorState message={(statusQuery.error as Error).message} />

  const status = statusQuery.data

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-textPrimary">Interactive Demo Center</h1>
          <p className="text-xs text-textMuted">
            Deterministic, offline-capable scenarios on isolated{' '}
            <span className="font-mono text-textPrimary">{status?.demo_db_path}</span>
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge tone="green">Offline Deterministic</StatusBadge>
          <button
            type="button"
            onClick={() => resetMutation.mutate()}
            disabled={resetMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded border border-borderSubtle bg-surface px-3 py-1.5 text-xs text-textPrimary hover:bg-elevated"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset Demo DB
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
        {(status?.scenarios ?? []).map((s) => (
          <SurfaceCard key={s.id} className="flex flex-col justify-between space-y-3">
            <div>
              <div className="text-sm font-semibold text-textPrimary">{s.title}</div>
              <p className="mt-1 text-xs text-textMuted">{s.description}</p>
            </div>
            <button
              type="button"
              disabled={runMutation.isPending}
              onClick={() => runMutation.mutate(s.id)}
              className="inline-flex items-center justify-center gap-1.5 rounded bg-accentBlue px-3 py-1.5 text-xs font-medium text-white hover:bg-accentBlue/90 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              Run Scenario
            </button>
          </SurfaceCard>
        ))}
      </div>

      {scenarioResult && (
        <SurfaceCard className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-textPrimary">{scenarioResult.title}</h2>
            <StatusBadge tone="purple">Session: {scenarioResult.session_id}</StatusBadge>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <MetricTile label="Original Tokens" value={scenarioResult.original_tokens} accent="neutral" />
            <MetricTile label="Active Tokens" value={scenarioResult.active_tokens} accent="blue" />
            <MetricTile
              label="Token Reduction"
              value={`${scenarioResult.reduction_pct.toFixed(1)}%`}
              accent="green"
            />
            <MetricTile label="Anchors" value={scenarioResult.anchor_count} accent="green" />
            <MetricTile
              label="Summaries / Pruned"
              value={`${scenarioResult.summary_count} / ${scenarioResult.pruned_count}`}
              accent="purple"
            />
          </div>
          <div>
            <div className="mb-1 text-xs font-medium text-textMuted">Reconstructed Active Context</div>
            <pre className="whitespace-pre-wrap rounded bg-canvas p-3 font-mono text-xs text-textPrimary">
              {scenarioResult.reconstructed_context}
            </pre>
          </div>
        </SurfaceCard>
      )}

      {workflowStages && (
        <div className="space-y-3">
          <h2 className="text-base font-semibold text-textPrimary">
            5-Session TaskFlow Software Development Assistant Workflow
          </h2>
          {workflowStages.map((st) => (
            <SurfaceCard key={st.stage_number} className="space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold text-textPrimary">
                  Stage {st.stage_number}: {st.title}
                </span>
                <div className="flex gap-2">
                  <StatusBadge tone="blue">{st.commit_ids.length} Commits</StatusBadge>
                  <StatusBadge tone="green">
                    {st.token_savings_pct.toFixed(1)}% Token Savings
                  </StatusBadge>
                </div>
              </div>
              <div className="text-textMuted">
                Tokens: {st.original_tokens} → {st.active_tokens}
              </div>
              <div className="flex flex-wrap gap-1.5">
                {st.decisions.map((d, i) => (
                  <StatusBadge key={i} tone="neutral">
                    {d}
                  </StatusBadge>
                ))}
              </div>
            </SurfaceCard>
          ))}
        </div>
      )}
    </div>
  )
}
