import React from 'react'
import { AlertTriangle, CheckCircle2, Info, Loader2, X, XCircle } from 'lucide-react'
import { AnimatePresence, motion } from 'framer-motion'
import { useAppContext } from '../hooks/useAppContext'

export function SurfaceCard({
  children,
  className = '',
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <div
      className={`rounded-lg border border-borderSubtle bg-surface p-4 shadow-sm ${className}`}
    >
      {children}
    </div>
  )
}

export function MetricTile({
  label,
  value,
  sublabel,
  accent = 'blue',
}: {
  label: string
  value: string | number
  sublabel?: string
  accent?: 'blue' | 'green' | 'purple' | 'amber' | 'red' | 'neutral'
}) {
  const accentMap: Record<string, string> = {
    blue: 'border-l-accentBlue',
    green: 'border-l-accentGreen',
    purple: 'border-l-accentPurple',
    amber: 'border-l-accentAmber',
    red: 'border-l-accentRed',
    neutral: 'border-l-borderSubtle',
  }
  return (
    <div
      className={`rounded-lg border border-borderSubtle border-l-4 ${accentMap[accent]} bg-surface px-4 py-3`}
    >
      <div className="text-xs font-medium uppercase tracking-wider text-textMuted">{label}</div>
      <div className="mt-1 font-mono text-2xl font-semibold text-textPrimary">{value}</div>
      {sublabel && <div className="mt-0.5 text-xs text-textMuted">{sublabel}</div>}
    </div>
  )
}

export function StatusBadge({
  tone,
  children,
}: {
  tone: 'blue' | 'green' | 'purple' | 'amber' | 'red' | 'neutral'
  children: React.ReactNode
}) {
  const styles: Record<string, string> = {
    blue: 'bg-accentBlue/15 text-accentBlue border-accentBlue/30',
    green: 'bg-accentGreen/15 text-accentGreen border-accentGreen/30',
    purple: 'bg-accentPurple/15 text-accentPurple border-accentPurple/30',
    amber: 'bg-accentAmber/15 text-accentAmber border-accentAmber/30',
    red: 'bg-accentRed/15 text-accentRed border-accentRed/30',
    neutral: 'bg-elevated text-textMuted border-borderSubtle',
  }
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-medium ${styles[tone]}`}
    >
      {children}
    </span>
  )
}

export function LoadingState({ label = 'Loading backend state...' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 rounded-lg border border-borderSubtle bg-surface py-12 text-sm text-textMuted">
      <Loader2 className="h-4 w-4 animate-spin text-accentBlue" />
      <span>{label}</span>
    </div>
  )
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-accentRed/40 bg-accentRed/10 p-4 text-sm text-textPrimary">
      <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-accentRed" />
      <div>
        <div className="font-medium text-accentRed">Backend Request Error</div>
        <div className="mt-0.5 text-textMuted">{message}</div>
      </div>
    </div>
  )
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string
  description: string
  action?: React.ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-borderSubtle bg-surface/60 px-6 py-12 text-center">
      <Info className="h-8 w-8 text-textMuted" />
      <h3 className="mt-3 text-base font-medium text-textPrimary">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-textMuted">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = 'Confirm',
  danger = false,
  onConfirm,
  onCancel,
}: {
  open: boolean
  title: string
  description: string
  confirmLabel?: string
  danger?: boolean
  onConfirm: () => void
  onCancel: () => void
}) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
      <div className="w-full max-w-md rounded-lg border border-borderSubtle bg-surface p-5 shadow-xl">
        <div className="flex items-center gap-2">
          <AlertTriangle className={`h-5 w-5 ${danger ? 'text-accentAmber' : 'text-accentBlue'}`} />
          <h3 className="text-base font-semibold text-textPrimary">{title}</h3>
        </div>
        <p className="mt-2 text-sm text-textMuted">{description}</p>
        <div className="mt-5 flex justify-end gap-2">
          <button
            type="button"
            onClick={onCancel}
            className="rounded border border-borderSubtle bg-elevated px-3 py-1.5 text-sm text-textPrimary hover:bg-borderSubtle/40"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className={`rounded px-3 py-1.5 text-sm font-medium text-white ${
              danger
                ? 'bg-accentAmber hover:bg-accentAmber/90 text-black'
                : 'bg-accentBlue hover:bg-accentBlue/90'
            }`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  )
}

export function ToastContainer() {
  const { toasts, dismissToast } = useAppContext()
  const iconFor = (kind: string) => {
    if (kind === 'success') return <CheckCircle2 className="h-4 w-4 text-accentGreen" />
    if (kind === 'error') return <XCircle className="h-4 w-4 text-accentRed" />
    if (kind === 'warning') return <AlertTriangle className="h-4 w-4 text-accentAmber" />
    return <Info className="h-4 w-4 text-accentBlue" />
  }
  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2">
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            className="flex items-center gap-2.5 rounded-lg border border-borderSubtle bg-elevated px-3.5 py-2.5 text-sm text-textPrimary shadow-lg"
          >
            {iconFor(t.kind)}
            <span>{t.message}</span>
            <button
              type="button"
              onClick={() => dismissToast(t.id)}
              className="ml-2 text-textMuted hover:text-textPrimary"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}
