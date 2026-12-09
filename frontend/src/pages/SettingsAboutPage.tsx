import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { ShieldCheck } from 'lucide-react'
import { api } from '../services/api'
import { useAppContext } from '../hooks/useAppContext'
import { ErrorState, LoadingState, StatusBadge, SurfaceCard } from '../components/UIPrimitives'

export function SettingsAboutPage() {
  const { dbPath } = useAppContext()
  const { data, isLoading, error } = useQuery({
    queryKey: ['settings', dbPath],
    queryFn: () => api.getSettings(dbPath || undefined),
  })

  if (isLoading) return <LoadingState label="Loading Key-Safe Settings..." />
  if (error) return <ErrorState message={(error as Error).message} />

  const s = data as Record<string, Record<string, unknown>>

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-textPrimary">Settings &amp; About</h1>
          <p className="text-xs text-textMuted">
            Key-safe configuration visibility (all API credentials and secrets are redacted)
          </p>
        </div>
        <StatusBadge tone="green">
          <ShieldCheck className="h-3.5 w-3.5" />
          Secrets Redacted
        </StatusBadge>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 text-xs">
        <SurfaceCard className="space-y-2">
          <h2 className="text-sm font-semibold text-textPrimary">Application</h2>
          <pre className="rounded bg-canvas p-3 font-mono text-textPrimary">
            {JSON.stringify(s.application, null, 2)}
          </pre>
        </SurfaceCard>
        <SurfaceCard className="space-y-2">
          <h2 className="text-sm font-semibold text-textPrimary">Runtime Mode &amp; Storage</h2>
          <pre className="rounded bg-canvas p-3 font-mono text-textPrimary">
            {JSON.stringify(s.mode, null, 2)}
          </pre>
        </SurfaceCard>
        <SurfaceCard className="space-y-2">
          <h2 className="text-sm font-semibold text-textPrimary">Provider Availability (Boolean Only)</h2>
          <pre className="rounded bg-canvas p-3 font-mono text-textPrimary">
            {JSON.stringify(s.providers, null, 2)}
          </pre>
        </SurfaceCard>
        <SurfaceCard className="space-y-2">
          <h2 className="text-sm font-semibold text-textPrimary">Tokenizer &amp; Security</h2>
          <pre className="rounded bg-canvas p-3 font-mono text-textPrimary">
            {JSON.stringify({ tokenizer: s.tokenizer, security: s.security }, null, 2)}
          </pre>
        </SurfaceCard>
      </div>
    </div>
  )
}
