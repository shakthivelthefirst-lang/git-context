import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Download } from 'lucide-react'
import { api } from '../services/api'
import {
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
  SurfaceCard,
} from '../components/UIPrimitives'

export function BenchmarksPage() {
  const [workload, setWorkload] = useState('all')
  const [strategyFilter, setStrategyFilter] = useState('All')

  const { data, isLoading, error } = useQuery({
    queryKey: ['benchmarks'],
    queryFn: api.getBenchmarks,
  })

  if (isLoading) return <LoadingState label="Loading Phase 4 Benchmark Results..." />
  if (error) return <ErrorState message={(error as Error).message} />

  if (!data?.available || !data?.summary) {
    return (
      <EmptyState
        title="No Persisted Benchmarks Found"
        description="Run the Phase 4 benchmark suite to generate benchmarks/results/benchmark_summary.json."
      />
    )
  }

  const summary = data.summary as Record<string, unknown>
  const workloadsObj = (summary.workloads ?? {}) as Record<string, Record<string, unknown>>
  const workloadNames = Object.keys(workloadsObj)

  const rows: Array<{
    workload: string
    strategy: string
    token_reduction_pct: number
    exact_match_accuracy: number
    instruction_retention_rate: number
    assembly_latency_ms: number
  }> = []

  for (const [wName, wVal] of Object.entries(workloadsObj)) {
    if (workload !== 'all' && wName !== workload) continue
    const strategies = (wVal.strategies ?? {}) as Record<string, Record<string, unknown>>
    for (const [sName, sVal] of Object.entries(strategies)) {
      if (strategyFilter !== 'All' && sName !== strategyFilter) continue
      const tok = (sVal.token_metrics ?? {}) as Record<string, number>
      const qual = (sVal.quality_metrics ?? {}) as Record<string, number>
      const perf = (sVal.performance_metrics ?? {}) as Record<string, number>
      rows.push({
        workload: wName,
        strategy: sName,
        token_reduction_pct: Number(tok.token_reduction_pct ?? 0),
        exact_match_accuracy: Number((qual.exact_match_accuracy ?? 0) * 100),
        instruction_retention_rate: Number((qual.instruction_retention_rate ?? 0) * 100),
        assembly_latency_ms: Number(perf.assembly_latency_ms ?? 0),
      })
    }
  }

  const methodology = (data.methodology ?? {}) as Record<string, string>
  const allStrategies = Array.from(new Set(rows.map((r) => r.strategy)))

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-textPrimary">Phase 4 Benchmark Results</h1>
          <p className="text-xs text-textMuted">
            Persisted comparative evaluation: Full History vs Conventional Summarization vs Truncation vs GitContext-AI
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href="/api/benchmarks/csv/strategy_comparison.csv"
            download="strategy_comparison.csv"
            className="inline-flex items-center gap-1 rounded border border-borderSubtle bg-surface px-2.5 py-1.5 text-xs text-textPrimary hover:bg-elevated"
          >
            <Download className="h-3.5 w-3.5" />
            strategy_comparison.csv
          </a>
          <button
            type="button"
            onClick={() => {
              const blob = new Blob([JSON.stringify(summary, null, 2)], {
                type: 'application/json',
              })
              const url = URL.createObjectURL(blob)
              const a = document.createElement('a')
              a.href = url
              a.download = 'benchmark_summary.json'
              a.click()
              URL.revokeObjectURL(url)
            }}
            className="inline-flex items-center gap-1 rounded border border-borderSubtle bg-surface px-2.5 py-1.5 text-xs text-textPrimary hover:bg-elevated"
          >
            <Download className="h-3.5 w-3.5" />
            benchmark_summary.json
          </button>
        </div>
      </div>

      {/* Selectors */}
      <SurfaceCard className="flex flex-wrap items-center gap-3 text-xs">
        <div>
          <span className="mr-2 text-textMuted">Dataset:</span>
          <select
            value={workload}
            onChange={(e) => setWorkload(e.target.value)}
            className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-textPrimary"
          >
            <option value="all">All Workloads</option>
            {workloadNames.map((w) => (
              <option key={w} value={w}>
                {w}
              </option>
            ))}
          </select>
        </div>
        <div>
          <span className="mr-2 text-textMuted">Strategy:</span>
          <select
            value={strategyFilter}
            onChange={(e) => setStrategyFilter(e.target.value)}
            className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-textPrimary"
          >
            <option value="All">All Strategies</option>
            {allStrategies.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
      </SurfaceCard>

      {/* Chart */}
      <SurfaceCard>
        <h2 className="mb-3 text-sm font-semibold text-textPrimary">
          Token Reduction (%) &amp; Exact-Match Accuracy (%)
        </h2>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={rows}>
              <CartesianGrid strokeDasharray="3 3" stroke="#30363D" />
              <XAxis dataKey="strategy" stroke="#8B949E" fontSize={11} />
              <YAxis stroke="#8B949E" fontSize={11} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#161B22',
                  borderColor: '#30363D',
                  color: '#E6EDF3',
                  fontSize: '12px',
                }}
              />
              <Legend />
              <Bar dataKey="token_reduction_pct" name="Token Reduction %" fill="#22C55E" />
              <Bar dataKey="exact_match_accuracy" name="Exact-Match %" fill="#3B82F6" />
              <Bar
                dataKey="instruction_retention_rate"
                name="Instruction Retention %"
                fill="#A855F7"
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </SurfaceCard>

      {/* Table */}
      <SurfaceCard>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-borderSubtle text-textMuted">
              <tr>
                <th className="py-2 pr-3">Workload</th>
                <th className="py-2 pr-3">Strategy</th>
                <th className="py-2 pr-3">Token Reduction</th>
                <th className="py-2 pr-3">Exact-Match</th>
                <th className="py-2 pr-3">Instruction Retention</th>
                <th className="py-2">Assembly Latency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle/60">
              {rows.map((r, idx) => (
                <tr key={idx} className="hover:bg-elevated/50">
                  <td className="py-2 pr-3 font-mono">{r.workload}</td>
                  <td className="py-2 pr-3 font-medium">
                    {r.strategy === 'gitcontext' ? (
                      <StatusBadge tone="green">gitcontext</StatusBadge>
                    ) : (
                      r.strategy
                    )}
                  </td>
                  <td className="py-2 pr-3 font-mono">{r.token_reduction_pct.toFixed(2)}%</td>
                  <td className="py-2 pr-3 font-mono">{r.exact_match_accuracy.toFixed(2)}%</td>
                  <td className="py-2 pr-3 font-mono">
                    {r.instruction_retention_rate.toFixed(2)}%
                  </td>
                  <td className="py-2 font-mono">{r.assembly_latency_ms.toFixed(2)} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SurfaceCard>

      {/* Methodology & Scope Disclosures */}
      <SurfaceCard className="space-y-2 text-xs">
        <h2 className="text-sm font-semibold text-textPrimary">
          Methodology &amp; Scope Disclosures
        </h2>
        {Object.entries(methodology).map(([k, v]) => (
          <p key={k} className="text-textMuted">
            <span className="font-mono text-textPrimary">{k}:</span> {v}
          </p>
        ))}
      </SurfaceCard>
    </div>
  )
}
