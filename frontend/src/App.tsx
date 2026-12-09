import React, { Suspense, lazy } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AppContextProvider } from './hooks/useAppContext'
import { MainLayout } from './layouts/MainLayout'
import { ErrorBoundary } from './components/ErrorBoundary'
import { LoadingState } from './components/UIPrimitives'

const OverviewPage = lazy(() =>
  import('./pages/OverviewPage').then((m) => ({ default: m.OverviewPage }))
)
const DAGExplorerPage = lazy(() =>
  import('./pages/DAGExplorerPage').then((m) => ({ default: m.DAGExplorerPage }))
)
const MemoryInspectorPage = lazy(() =>
  import('./pages/MemoryInspectorPage').then((m) => ({ default: m.MemoryInspectorPage }))
)
const BranchManagerPage = lazy(() =>
  import('./pages/BranchManagerPage').then((m) => ({ default: m.BranchManagerPage }))
)
const DiffMergePage = lazy(() =>
  import('./pages/DiffMergePage').then((m) => ({ default: m.DiffMergePage }))
)
const BenchmarksPage = lazy(() =>
  import('./pages/BenchmarksPage').then((m) => ({ default: m.BenchmarksPage }))
)
const SystemMetricsPage = lazy(() =>
  import('./pages/SystemMetricsPage').then((m) => ({ default: m.SystemMetricsPage }))
)
const DemoCenterPage = lazy(() =>
  import('./pages/DemoCenterPage').then((m) => ({ default: m.DemoCenterPage }))
)
const SettingsAboutPage = lazy(() =>
  import('./pages/SettingsAboutPage').then((m) => ({ default: m.SettingsAboutPage }))
)

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: 2,
      refetchOnWindowFocus: false,
    },
  },
})

function LazyRoute({ children }: { children: React.ReactNode }) {
  return (
    <ErrorBoundary>
      <Suspense fallback={<LoadingState label="Loading module..." />}>{children}</Suspense>
    </ErrorBoundary>
  )
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppContextProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<MainLayout />}>
              <Route
                index
                element={
                  <LazyRoute>
                    <OverviewPage />
                  </LazyRoute>
                }
              />
              <Route
                path="dag"
                element={
                  <LazyRoute>
                    <DAGExplorerPage />
                  </LazyRoute>
                }
              />
              <Route
                path="memory"
                element={
                  <LazyRoute>
                    <MemoryInspectorPage />
                  </LazyRoute>
                }
              />
              <Route
                path="branches"
                element={
                  <LazyRoute>
                    <BranchManagerPage />
                  </LazyRoute>
                }
              />
              <Route
                path="diff-merge"
                element={
                  <LazyRoute>
                    <DiffMergePage />
                  </LazyRoute>
                }
              />
              <Route
                path="benchmarks"
                element={
                  <LazyRoute>
                    <BenchmarksPage />
                  </LazyRoute>
                }
              />
              <Route
                path="metrics"
                element={
                  <LazyRoute>
                    <SystemMetricsPage />
                  </LazyRoute>
                }
              />
              <Route
                path="demo"
                element={
                  <LazyRoute>
                    <DemoCenterPage />
                  </LazyRoute>
                }
              />
              <Route
                path="settings"
                element={
                  <LazyRoute>
                    <SettingsAboutPage />
                  </LazyRoute>
                }
              />
            </Route>
          </Routes>
        </BrowserRouter>
      </AppContextProvider>
    </QueryClientProvider>
  )
}

export default App
