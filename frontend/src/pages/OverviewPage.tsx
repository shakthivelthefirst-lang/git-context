import React from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Link } from 'react-router-dom'
import { api } from '../services/api'
import { useAppContext } from '../hooks/useAppContext'
import {
  EmptyState,
  ErrorState,
  LoadingState,
  MetricTile,
  StatusBadge,
  SurfaceCard,
} from '../components/UIPrimitives'

const MEMORY_COLORS: Record<string, string> = {
  'Verbatim Anchors': '#22C55E',
  'Distilled Summaries': '#A855F7',
  'Pruned Ephemera': '#EF4444',
}

export function OverviewPage() {
  const { sessionId, dbPath } = useAppContext()
  const { data, isLoading, error } = useQuery({
    queryKey: ['overview', sessionId, dbPath],
    queryFn: () => api.getOverview(sessionId || undefined, dbPath || undefined),
  })

  if (isLoading) return <LoadingState label="Loading Overview Dashboard..." />
  if (error) return <ErrorState message={(error as Error).message} />
  if (!data || data.is_empty) {
    return (
      <div className="space-y-4">
        <h1 className="text-xl font-semibold text-textPrimary">Overview Dashboard</h1>
        <EmptyState
          title="No Commits in Active Session"
          description="This SQLite database or session has no commits yet. Run a deterministic scenario in the Demo Center or select an existing session."
          action={
            <Link
              to="/demo"
              className="rounded-md bg-accentBlue px-4 py-2 text-sm font-medium text-white hover:bg-accentBlue/90"
            >
              Open Demo Center
            </Link>
          }
        />
      </div>
    )
  }

  const memoryData = Object.entries(data.memory_distribution).map(([name, value]) => ({
    name,
    value,
  }))
  const decisionData = Object.entries(data.decision_distribution).map(([name, value]) => ({
    name,
    value,
  }))

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-textPrimary">Overview Dashboard</h1>
          <p className="text-xs text-textMuted">
            Session <span className="font-mono text-textPrimary">{data.session_id}</span> · Branch{' '}
            <span className="font-mono text-accentPurple">{data.active_branch}</span>
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge tone="green">
            {data.system_health['Provider Mode'] ?? 'Offline Deterministic'}
          </StatusBadge>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <MetricTile label="Total Commits" value={data.total_commits} accent="blue" />
        <MetricTile label="Active Branches" value={data.total_branches} accent="purple" />
        <MetricTile
          label="Active Context"
          value={`${data.active_context_tokens.toLocaleString()} tok`}
          sublabel={
            data.original_context_tokens != null
              ? `Orig: ${data.original_context_tokens.toLocaleString()} tok`
              : 'Orig: Not available'
          }
          accent="blue"
        />
        <MetricTile
          label="Token Reduction"
          value={data.token_reduction_pct != null ? `${data.token_reduction_pct.toFixed(1)}%` : 'N/A'}
          accent="green"
        />
        <MetricTile
          label="Memory Classes"
          value={`${data.preserved_anchor_count}A / ${data.distilled_summary_count}S / ${data.pruned_ephemera_count}P`}
          sublabel="Anchors · Summaries · Pruned"
          accent="amber"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <SurfaceCard className="lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold text-textPrimary">
            Active Context Token History
          </h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.commit_growth}>
                <CartesianGrid strokeDasharray="3 3" stroke="#30363D" />
                <XAxis dataKey="commit_short" stroke="#8B949E" fontSize={11} />
                <YAxis stroke="#8B949E" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#161B22',
                    borderColor: '#30363D',
                    color: '#E6EDF3',
                    fontSize: '12px',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="total_tokens"
                  stroke="#3B82F6"
                  fill="#3B82F6"
                  fillOpacity={0.2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SurfaceCard>

        <SurfaceCard>
          <h2 className="mb-3 text-sm font-semibold text-textPrimary">Memory Class Distribution</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={memoryData}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={45}
                  outerRadius={75}
                  paddingAngle={3}
                >
                  {memoryData.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={MEMORY_COLORS[entry.name] ?? '#6E7681'}
                    />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#161B22',
                    borderColor: '#30363D',
                    color: '#E6EDF3',
                    fontSize: '12px',
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </SurfaceCard>
      </div>

      {/* Branch Activity & Arbiter Decisions */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <SurfaceCard>
          <h2 className="mb-3 text-sm font-semibold text-textPrimary">Branch Activity</h2>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.branch_activity}>
                <CartesianGrid strokeDasharray="3 3" stroke="#30363D" />
                <XAxis dataKey="branch" stroke="#8B949E" fontSize={11} />
                <YAxis stroke="#8B949E" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#161B22',
                    borderColor: '#30363D',
                    color: '#E6EDF3',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="commits" fill="#A855F7" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SurfaceCard>

        <SurfaceCard>
          <h2 className="mb-3 text-sm font-semibold text-textPrimary">
            Compression Arbiter Decisions
          </h2>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={decisionData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#30363D" />
                <XAxis dataKey="name" stroke="#8B949E" fontSize={11} />
                <YAxis stroke="#8B949E" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#161B22',
                    borderColor: '#30363D',
                    color: '#E6EDF3',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="value" fill="#22C55E" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SurfaceCard>
      </div>

      {/* Recent Commits & Arbiter Table */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <SurfaceCard>
          <h2 className="mb-3 text-sm font-semibold text-textPrimary">Recent Commits</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-borderSubtle text-textMuted">
                <tr>
                  <th className="py-2 pr-3">Hash</th>
                  <th className="py-2 pr-3">Topic</th>
                  <th className="py-2 pr-3">Parents</th>
                  <th className="py-2">Tokens</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle/60">
                {data.recent_commits.slice(0, 8).map((c) => (
                  <tr key={c.commit_id} className="hover:bg-elevated/60">
                    <td className="py-2 pr-3 font-mono text-accentBlue">{c.short_hash}</td>
                    <td className="py-2 pr-3">{c.topic}</td>
                    <td className="py-2 pr-3 font-mono text-textMuted">{c.parent_short || 'root'}</td>
                    <td className="py-2 font-mono">{c.active_tokens}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SurfaceCard>

        <SurfaceCard>
          <h2 className="mb-3 text-sm font-semibold text-textPrimary">
            Recent Compression Arbiter Decisions
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-borderSubtle text-textMuted">
                <tr>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Topic</th>
                  <th className="py-2 pr-3">Tokens</th>
                  <th className="py-2">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle/60">
                {data.recent_arbiter_decisions.slice(0, 8).map((d, idx) => (
                  <tr key={idx} className="hover:bg-elevated/60">
                    <td className="py-2 pr-3">
                      <StatusBadge
                        tone={
                          d.action === 'KEEP'
                            ? 'green'
                            : d.action === 'SUMMARIZE'
                            ? 'purple'
                            : 'red'
                        }
                      >
                        {d.action}
                      </StatusBadge>
                    </td>
                    <td className="py-2 pr-3">{d.topic}</td>
                    <td className="py-2 pr-3 font-mono">
                      {d.original_tokens} → {d.resulting_tokens}
                    </td>
                    <td className="py-2 text-textMuted truncate max-w-[220px]">{d.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SurfaceCard>
      </div>
    </div>
  )
}
