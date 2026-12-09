import React, { createContext, useContext, useState } from 'react'

export interface ToastItem {
  id: string
  kind: 'success' | 'error' | 'info' | 'warning'
  message: string
}

interface AppContextValue {
  dbPath: string
  setDbPath: (p: string) => void
  sessionId: string
  setSessionId: (s: string) => void
  globalSearch: string
  setGlobalSearch: (q: string) => void
  toasts: ToastItem[]
  pushToast: (kind: ToastItem['kind'], message: string) => void
  dismissToast: (id: string) => void
}

const AppContext = createContext<AppContextValue | null>(null)

export function AppContextProvider({ children }: { children: React.ReactNode }) {
  const [dbPath, setDbPath] = useState<string>('')
  const [sessionId, setSessionId] = useState<string>('')
  const [globalSearch, setGlobalSearch] = useState<string>('')
  const [toasts, setToasts] = useState<ToastItem[]>([])

  const pushToast = (kind: ToastItem['kind'], message: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
    setToasts((prev) => [...prev, { id, kind, message }])
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 4500)
  }

  const dismissToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }

  return (
    <AppContext.Provider
      value={{
        dbPath,
        setDbPath,
        sessionId,
        setSessionId,
        globalSearch,
        setGlobalSearch,
        toasts,
        pushToast,
        dismissToast,
      }}
    >
      {children}
    </AppContext.Provider>
  )
}

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useAppContext must be used inside AppContextProvider')
  return ctx
}
