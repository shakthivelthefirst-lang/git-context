import React, { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  BarChart3,
  Brain,
  ChevronLeft,
  ChevronRight,
  Database,
  GitBranch,
  GitCommitHorizontal,
  GitCompareArrows,
  LayoutDashboard,
  PlayCircle,
  Search,
  Settings,
} from 'lucide-react'
import { api } from '../services/api'
import { useAppContext } from '../hooks/useAppContext'
import { StatusBadge, ToastContainer } from '../components/UIPrimitives'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/dag', label: 'DAG Explorer', icon: GitCommitHorizontal },
  { to: '/memory', label: 'Memory Inspector', icon: Brain },
  { to: '/branches', label: 'Branch Manager', icon: GitBranch },
  { to: '/diff-merge', label: 'Diff & Merge', icon: GitCompareArrows },
  { to: '/benchmarks', label: 'Benchmark Results', icon: BarChart3 },
  { to: '/metrics', label: 'System Metrics', icon: Activity },
  { to: '/demo', label: 'Demo Center', icon: PlayCircle },
  { to: '/settings', label: 'Settings / About', icon: Settings },
]

export function MainLayout() {
  const [collapsed, setCollapsed] = useState(false)
  const { dbPath, setDbPath, sessionId, setSessionId, globalSearch, setGlobalSearch } =
    useAppContext()

  const healthQuery = useQuery({
    queryKey: ['health', dbPath],
    queryFn: () => api.getHealth(dbPath || undefined),
    refetchInterval: 15000,
  })

  const overviewQuery = useQuery({
    queryKey: ['overview', sessionId, dbPath],
    queryFn: () => api.getOverview(sessionId || undefined, dbPath || undefined),
    refetchInterval: 15000,
  })

  const sessions = healthQuery.data?.sessions ?? []
  const activeBranch = overviewQuery.data?.active_branch ?? 'main'
  const headShort = overviewQuery.data?.head_commit_short ?? 'none'
  const activeTokens = overviewQuery.data?.active_context_tokens ?? 0
  const dbHealthy = healthQuery.isSuccess && healthQuery.data?.status === 'ok'

  return (
    <div className="flex min-h-screen bg-canvas text-textPrimary">
      {/* Collapsible Left Sidebar */}
      <aside
        className={`flex flex-col border-r border-borderSubtle bg-surface transition-all duration-200 ${
          collapsed ? 'w-16' : 'w-64'
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-borderSubtle px-3">
          {!collapsed && (
            <div className="flex items-center gap-2 overflow-hidden">
              <GitBranch className="h-5 w-5 shrink-0 text-accentBlue" />
              <div className="truncate">
                <div className="text-sm font-semibold tracking-tight text-textPrimary">
                  GitContext-AI
                </div>
                <div className="text-[11px] text-textMuted">Semantic DAG Engine</div>
              </div>
            </div>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="rounded p-1 text-textMuted hover:bg-elevated hover:text-textPrimary"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-2">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-accentBlue/15 text-accentBlue border border-accentBlue/30'
                    : 'text-textMuted hover:bg-elevated hover:text-textPrimary border border-transparent'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </NavLink>
          ))}
        </nav>

        {!collapsed && (
          <div className="space-y-2.5 border-t border-borderSubtle p-3 text-xs">
            <div>
              <label className="mb-1 block text-[11px] uppercase tracking-wider text-textMuted">
                Active Session
              </label>
              <select
                value={sessionId}
                onChange={(e) => setSessionId(e.target.value)}
                className="w-full rounded border border-borderSubtle bg-canvas px-2 py-1.5 text-xs text-textPrimary focus:border-accentBlue focus:outline-none"
              >
                <option value="">Auto ({sessions[0] ?? 'default'})</option>
                {sessions.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-[11px] uppercase tracking-wider text-textMuted">
                SQLite DB Override
              </label>
              <input
                type="text"
                value={dbPath}
                onChange={(e) => setDbPath(e.target.value)}
                placeholder={healthQuery.data?.sqlite_path ?? 'gitcontext.db'}
                className="w-full rounded border border-borderSubtle bg-canvas px-2 py-1.5 font-mono text-xs text-textPrimary placeholder:text-textMuted/60 focus:border-accentBlue focus:outline-none"
              />
            </div>
          </div>
        )}
      </aside>

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Top Navigation Bar */}
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-borderSubtle bg-surface px-5 py-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="purple">
              <GitBranch className="h-3 w-3" />
              <span>{activeBranch}</span>
            </StatusBadge>
            <StatusBadge tone="blue">
              <GitCommitHorizontal className="h-3 w-3" />
              <span className="font-mono">HEAD {headShort}</span>
            </StatusBadge>
            <StatusBadge tone={dbHealthy ? 'green' : 'red'}>
              <Database className="h-3 w-3" />
              <span>{dbHealthy ? 'SQLite Connected' : 'DB Error'}</span>
            </StatusBadge>
            <StatusBadge tone="neutral">
              <span className="font-mono">{activeTokens.toLocaleString()} active tokens</span>
            </StatusBadge>
          </div>

          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-textMuted" />
            <input
              type="text"
              value={globalSearch}
              onChange={(e) => setGlobalSearch(e.target.value)}
              placeholder="Filter commits, anchors, topics..."
              className="w-full rounded-md border border-borderSubtle bg-canvas py-1.5 pl-8 pr-3 text-xs text-textPrimary placeholder:text-textMuted focus:border-accentBlue focus:outline-none"
            />
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-5">
          <Outlet />
        </main>
      </div>

      <ToastContainer />
    </div>
  )
}
