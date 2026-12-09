import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Copy, Lock, ShieldCheck } from 'lucide-react'
import { api } from '../services/api'
import { useAppContext } from '../hooks/useAppContext'
import {
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
  SurfaceCard,
} from '../components/UIPrimitives'

type TabKey = 'anchors' | 'summaries' | 'ephemera' | 'arbiter' | 'reconstruct'

export function MemoryInspectorPage() {
  const { sessionId, dbPath, globalSearch, pushToast } = useAppContext()
  const [tab, setTab] = useState<TabKey>('anchors')
  const [topicFilter, setTopicFilter] = useState('All')
  const [commitFilter, setCommitFilter] = useState('All')
  const [actionFilter, setActionFilter] = useState('All')
  const [queryText, setQueryText] = useState('')
  const [reconstructCommitId, setReconstructCommitId] = useState('')

  const effectiveQuery = queryText || globalSearch

  const memoryQuery = useQuery({
    queryKey: ['memory', sessionId, dbPath, effectiveQuery, topicFilter, commitFilter, actionFilter],
    queryFn: () =>
      api.getMemory({
        sessionId: sessionId || undefined,
        dbPath: dbPath || undefined,
        query: effectiveQuery,
        topic: topicFilter,
        commitId: commitFilter,
        action: actionFilter,
      }),
  })

  const targetCommit = reconstructCommitId || memoryQuery.data?.active_head_id || ''
  const reconstructQuery = useQuery({
    queryKey: ['reconstruct', targetCommit, sessionId, dbPath],
    queryFn: () => api.reconstructMemory(targetCommit, sessionId || undefined, dbPath || undefined),
    enabled: tab === 'reconstruct' && Boolean(targetCommit),
  })

  if (memoryQuery.isLoading) return <LoadingState label="Loading Memory Inspector..." />
  if (memoryQuery.error) return <ErrorState message={(memoryQuery.error as Error).message} />

  const data = memoryQuery.data
  if (!data) return null

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-textPrimary">Memory Inspector</h1>
          <p className="text-xs text-textMuted">
            Transparent 3-class memory classification &amp; Compression Arbiter audit log
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <StatusBadge tone="green">{data.anchors.length} Anchors</StatusBadge>
          <StatusBadge tone="purple">{data.summaries.length} Summaries</StatusBadge>
          <StatusBadge tone="red">{data.ephemera.length} Ephemera</StatusBadge>
          <StatusBadge tone="blue">{data.decisions.length} Decisions</StatusBadge>
        </div>
      </div>

      {/* Filters */}
      <SurfaceCard className="flex flex-wrap items-center gap-2.5">
        <input
          type="text"
          value={queryText}
          onChange={(e) => setQueryText(e.target.value)}
          placeholder="Search content, IDs, reasons..."
          className="flex-1 min-w-[180px] rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-xs text-textPrimary"
        />
        <select
          value={topicFilter}
          onChange={(e) => setTopicFilter(e.target.value)}
          className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-xs text-textPrimary"
        >
          <option value="All">All Topics</option>
          {data.topics.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <select
          value={commitFilter}
          onChange={(e) => setCommitFilter(e.target.value)}
          className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 font-mono text-xs text-textPrimary"
        >
          <option value="All">All Commits</option>
          {data.commits.map((c) => (
            <option key={c.commit_id} value={c.commit_id}>
              {c.commit_id.slice(0, 10)} ({c.topic})
            </option>
          ))}
        </select>
        {tab === 'arbiter' && (
          <select
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 text-xs text-textPrimary"
          >
            <option value="All">All Actions</option>
            <option value="KEEP">KEEP</option>
            <option value="SUMMARIZE">SUMMARIZE</option>
            <option value="DISCARD">DISCARD</option>
          </select>
        )}
      </SurfaceCard>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1 border-b border-borderSubtle pb-2">
        {(
          [
            ['anchors', `Verbatim Anchors (${data.anchors.length})`],
            ['summaries', `Distilled Summaries (${data.summaries.length})`],
            ['ephemera', `Pruned Ephemera (${data.ephemera.length})`],
            ['arbiter', `Compression Arbiter (${data.decisions.length})`],
            ['reconstruct', 'Historical Reconstruction'],
          ] as [TabKey, string][]
        ).map(([k, label]) => (
          <button
            key={k}
            type="button"
            onClick={() => setTab(k)}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === k
                ? 'bg-accentBlue text-white'
                : 'bg-surface text-textMuted hover:bg-elevated hover:text-textPrimary'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {tab === 'anchors' && (
        <div className="space-y-3">
          {data.anchors.length === 0 ? (
            <EmptyState
              title="No Verbatim Anchors"
              description="No protected anchors match the current filters."
            />
          ) : (
            data.anchors.map((a) => (
              <SurfaceCard key={a.rep_id} className="border-l-4 border-l-accentGreen space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge tone="green">
                      <Lock className="h-3 w-3" />
                      PROTECTED: IMMUTABLE ANCHOR
                    </StatusBadge>
                    <StatusBadge tone="blue">
                      <ShieldCheck className="h-3 w-3" />
                      {a.integrity_status}
                    </StatusBadge>
                    <span className="font-mono text-xs text-textMuted">{a.topic}</span>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-textMuted">
                    <span className="font-mono">{a.token_count} tok</span>
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard?.writeText(a.content)
                        pushToast('info', 'Copied anchor wording')
                      }}
                      className="rounded border border-borderSubtle px-2 py-0.5 hover:text-textPrimary"
                    >
                      <Copy className="inline h-3 w-3 mr-1" />
                      Copy
                    </button>
                  </div>
                </div>
                <pre className="whitespace-pre-wrap rounded bg-canvas p-3 font-sans text-sm text-textPrimary">
                  {a.content}
                </pre>
                <div className="flex flex-wrap gap-4 text-[11px] text-textMuted">
                  <span>Reason: {a.preservation_reason}</span>
                  <span className="font-mono">Record: {a.record_id}</span>
                  <span className="font-mono">Commit: {a.commit_id.slice(0, 12)}</span>
                </div>
              </SurfaceCard>
            ))
          )}
        </div>
      )}

      {tab === 'summaries' && (
        <div className="space-y-3">
          {data.summaries.length === 0 ? (
            <EmptyState
              title="No Distilled Summaries"
              description="No summaries match the current filters."
            />
          ) : (
            data.summaries.map((s) => (
              <SurfaceCard key={s.rep_id} className="border-l-4 border-l-accentPurple space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <StatusBadge tone="purple">DISTILLED SUMMARY</StatusBadge>
                    {s.is_milestone_extraction && (
                      <StatusBadge tone="amber">Milestone Extracted</StatusBadge>
                    )}
                    <span className="font-mono text-xs text-textMuted">{s.topic}</span>
                  </div>
                  <span className="font-mono text-xs text-textMuted">{s.token_count} tok</span>
                </div>
                <p className="rounded bg-canvas p-3 text-sm text-textPrimary">
                  {s.compressed_content}
                </p>
                {s.original_content && (
                  <details className="text-xs">
                    <summary className="cursor-pointer text-textMuted hover:text-textPrimary">
                      View Original Source Record ({s.record_id})
                    </summary>
                    <pre className="mt-1 whitespace-pre-wrap rounded bg-canvas p-2 text-textMuted">
                      {s.original_content}
                    </pre>
                  </details>
                )}
              </SurfaceCard>
            ))
          )}
        </div>
      )}

      {tab === 'ephemera' && (
        <div className="space-y-3">
          {data.ephemera.length === 0 ? (
            <EmptyState
              title="No Pruned Ephemera"
              description="No discarded or garbage-collection-marked records match."
            />
          ) : (
            data.ephemera.map((e) => (
              <SurfaceCard key={e.rep_id} className="border-l-4 border-l-accentRed space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <StatusBadge tone="red">PRUNED EPHEMERA</StatusBadge>
                    <StatusBadge tone="neutral">{e.storage_status}</StatusBadge>
                    <span className="font-mono text-xs text-textMuted">{e.topic}</span>
                  </div>
                  <span className="font-mono text-xs text-textMuted">
                    Saved {e.original_tokens} tok
                  </span>
                </div>
                <div className="text-xs text-textPrimary">Reason: {e.pruning_reason}</div>
                <div className="flex flex-wrap gap-4 font-mono text-[11px] text-textMuted">
                  <span>Record: {e.record_id}</span>
                  <span>Commit: {e.commit_id.slice(0, 12)}</span>
                </div>
              </SurfaceCard>
            ))
          )}
        </div>
      )}

      {tab === 'arbiter' && (
        <SurfaceCard>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-borderSubtle text-textMuted">
                <tr>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Class</th>
                  <th className="py-2 pr-3">Topic</th>
                  <th className="py-2 pr-3">Tokens</th>
                  <th className="py-2">Arbiter Explanation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle/60">
                {data.decisions.map((d) => (
                  <tr key={d.decision_id} className="hover:bg-elevated/50">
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
                    <td className="py-2 pr-3 font-mono text-textMuted">{d.assigned_class}</td>
                    <td className="py-2 pr-3">{d.topic}</td>
                    <td className="py-2 pr-3 font-mono">
                      {d.original_tokens} → {d.resulting_tokens}
                    </td>
                    <td className="py-2 text-textPrimary">{d.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SurfaceCard>
      )}

      {tab === 'reconstruct' && (
        <SurfaceCard className="space-y-3">
          <div className="flex flex-wrap items-center gap-3">
            <label className="text-xs font-medium text-textMuted">Inspect Commit:</label>
            <select
              value={targetCommit}
              onChange={(e) => setReconstructCommitId(e.target.value)}
              className="rounded border border-borderSubtle bg-canvas px-2.5 py-1.5 font-mono text-xs text-textPrimary"
            >
              {data.commits.map((c) => (
                <option key={c.commit_id} value={c.commit_id}>
                  {c.commit_id.slice(0, 12)} · {c.topic}
                </option>
              ))}
            </select>
          </div>
          {reconstructQuery.isLoading && <LoadingState label="Reconstructing historical context..." />}
          {reconstructQuery.data && (
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap gap-2">
                <StatusBadge tone="blue">
                  Active Tokens: {String(reconstructQuery.data.total_active_tokens ?? 0)}
                </StatusBadge>
                <StatusBadge tone={reconstructQuery.data.is_current_head ? 'green' : 'amber'}>
                  {reconstructQuery.data.is_current_head ? 'Current HEAD' : 'Historical Snapshot'}
                </StatusBadge>
              </div>
              <pre className="whitespace-pre-wrap rounded bg-canvas p-3 font-mono text-xs text-textPrimary">
                {JSON.stringify(reconstructQuery.data, null, 2)}
              </pre>
            </div>
          )}
        </SurfaceCard>
      )}
    </div>
  )
}
