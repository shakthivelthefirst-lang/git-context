import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Play } from 'lucide-react'
import { api } from '../services/api'
import { useAppContext } from '../hooks/useAppContext'
import {
  ErrorState,
  LoadingState,
  MetricTile,
  StatusBadge,
  SurfaceCard,
} from '../components/UIPrimitives'

export function SystemMetricsPage() {
  const { sessionId, dbPath, pushToast } = useAppContext()
  const [benchCommits, setBenchCommits] = useState(50)

  const metricsQuery = useQuery({
    queryKey: ['metrics', sessionId, dbPath],
    queryFn: () => api.getMetrics(sessionId || undefined, dbPath || undefined),
  })

  const benchMutation = useMutation({
    mutationFn: () => api.runLocalBenchmark(benchCommits),
    onSuccess: () => pushToast('success', `Completed ${benchCommits}-commit isolated benchmark`),
    onError: (err: Error) => pushToast('error', err.message),
  })

  if (metricsQuery.isLoading) return <LoadingState label="Loading System Metrics..." />
  if (metricsQuery.error) return <ErrorState message={(metricsQuery.error as Error).message} />

  const m = metricsQuery.data as Record<string, unknown>
  const tok = (m.token_metrics ?? {}) as Record<string, number | string>

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-textPrimary">System Metrics</h1>
        <p className="text-xs text-textMuted">
          Storage, token accounting, VCS health, and isolated scalability telemetry
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricTile label="Storage Backend" value={String(m.storage_backend ?? 'SQLite')} accent="blue" />
        <MetricTile label="DB Size" value={String(m.db_size_display ?? 'N/A')} accent="purple" />
        <MetricTile label="Representations" value={Number(m.representation_count ?? 0)} accent="green" />
        <MetricTile label="Merge Commits" value={Number(m.merge_commits ?? 0)} accent="amber" />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <SurfaceCard className="space-y-2 text-xs">
          <h2 className="text-sm font-semibold text-textPrimary">Token Accounting</h2>
          <div className="grid grid-cols-2 gap-2">
            <div>Original Tokens: <span className="font-mono">{String(tok.original_tokens ?? 0)}</span></div>
            <div>Active Tokens: <span className="font-mono">{String(tok.active_context_tokens ?? 0)}</span></div>
            <div>Anchor Tokens: <span className="font-mono">{String(tok.retained_verbatim_tokens ?? 0)}</span></div>
            <div>Summary Tokens: <span className="font-mono">{String(tok.distilled_summary_tokens ?? 0)}</span></div>
            <div>Pruned Tokens: <span className="font-mono">{String(tok.pruned_tokens ?? 0)}</span></div>
            <div>Counting Mode: <StatusBadge tone="neutral">{String(m.counting_mode ?? 'estimated')}</StatusBadge></div>
          </div>
        </SurfaceCard>

        <SurfaceCard className="space-y-2 text-xs">
          <h2 className="text-sm font-semibold text-textPrimary">Runtime &amp; Provider Status</h2>
          <div className="grid grid-cols-2 gap-2">
            <div>DB Health: <StatusBadge tone="green">{String(m.db_health ?? 'OK')}</StatusBadge></div>
            <div>PostgreSQL: <span className="font-mono">{String(m.postgres_status ?? 'Not configured')}</span></div>
            <div>LLM Provider: <span className="font-mono">{String(m.llm_provider ?? 'offline')}</span></div>
            <div>LLM Model: <span className="font-mono">{String(m.llm_model ?? 'rule-based')}</span></div>
            <div>Tokenizer: <span className="font-mono">{String(m.tokenizer_impl ?? 'Deterministic')}</span></div>
            <div>Connectivity: <span className="font-mono">{String(m.connectivity_status ?? 'Offline')}</span></div>
          </div>
        </SurfaceCard>
      </div>

      <SurfaceCard className="space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-textPrimary">
              Isolated Local Micro-Benchmark
            </h2>
            <p className="text-textMuted">
              Runs in a temporary SQLite directory without touching your working database.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={benchCommits}
              onChange={(e) => setBenchCommits(Number(e.target.value))}
              className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-textPrimary"
            >
              <option value={25}>25 commits</option>
              <option value={50}>50 commits</option>
              <option value={100}>100 commits</option>
            </select>
            <button
              type="button"
              disabled={benchMutation.isPending}
              onClick={() => benchMutation.mutate()}
              className="inline-flex items-center gap-1 rounded bg-accentBlue px-3 py-1.5 font-medium text-white hover:bg-accentBlue/90 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {benchMutation.isPending ? 'Running...' : 'Run Benchmark'}
            </button>
          </div>
        </div>
        {benchMutation.data && (
          <pre className="rounded bg-canvas p-3 font-mono text-xs text-accentGreen">
            {JSON.stringify(benchMutation.data.results, null, 2)}
          </pre>
        )}
      </SurfaceCard>
    </div>
  )
}
