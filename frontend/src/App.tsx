import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import { Layout } from './app/Layout'
import { Spinner } from './components/ui'
import { ConnectionStudioLayout } from './features/connection-studio/ConnectionStudioLayout'
import { InstanceConnectorPage } from './features/connection/InstanceConnectorPage'
import { CompatibilityCheckPage } from './features/compatibility/CompatibilityCheckPage'
import { EnvironmentExplorerPage } from './features/environments/EnvironmentExplorerPage'
import { OverviewPage } from './features/overview/OverviewPage'
import { TargetRegistrationPage } from './features/targets/TargetRegistrationPage'

// Graph-dependent workspaces are lazy loaded to keep the initial shell small.
const StateSpaceExplorerPage = lazy(() =>
  import('./features/state-space/StateSpaceExplorerPage').then((module) => ({
    default: module.StateSpaceExplorerPage,
  })),
)

const ExperimentLabPage = lazy(() => import('./features/experiments/ExperimentLabPage').then((m) => ({ default: m.ExperimentLabPage })))
const TransitionIntelligencePage = lazy(() => import('./features/experiments/TransitionIntelligencePage').then((m) => ({ default: m.TransitionIntelligencePage })))
const SafetyRecoveryPage = lazy(() => import('./features/experiments/SafetyRecoveryPage').then((m) => ({ default: m.SafetyRecoveryPage })))
const AnalyticsPage = lazy(() => import('./features/experiments/AnalyticsPage').then((m) => ({ default: m.AnalyticsPage })))
const FaultIntelligencePage = lazy(() => import('./features/intelligence/FaultIntelligencePage').then((m) => ({ default: m.FaultIntelligencePage })))
const ReleasePlanningPage = lazy(() => import('./features/intelligence/ReleasePlanningPage').then((m) => ({ default: m.ReleasePlanningPage })))
const DistributedConsistencyPage = lazy(() => import('./features/consistency/DistributedConsistencyPage').then((m) => ({ default: m.DistributedConsistencyPage })))
const DeveloperToolsPage = lazy(() => import('./features/developer-tools/DeveloperToolsPage').then((m) => ({ default: m.DeveloperToolsPage })))

function loading(page: React.ReactNode) {
  return <Suspense fallback={<Spinner label="Loading module…" />}>{page}</Suspense>
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<OverviewPage />} />

        <Route path="/connection-studio" element={<ConnectionStudioLayout />}>
          <Route index element={<InstanceConnectorPage />} />
          <Route path="environments" element={<EnvironmentExplorerPage />} />
          <Route path="targets" element={<TargetRegistrationPage />} />
          <Route path="compatibility" element={<CompatibilityCheckPage />} />
        </Route>

        <Route
          path="/state-space-explorer"
          element={
            <Suspense fallback={<Spinner label="Loading State Space Explorer…" />}>
              <StateSpaceExplorerPage />
            </Suspense>
          }
        />

        <Route path="/experiment-runner" element={loading(<ExperimentLabPage />)} />
        <Route path="/transition-intelligence" element={loading(<TransitionIntelligencePage />)} />
        <Route path="/safety-and-recovery" element={loading(<SafetyRecoveryPage />)} />
        <Route path="/fault-intelligence" element={loading(<FaultIntelligencePage />)} />
        <Route path="/safe-path-discovery" element={loading(<ReleasePlanningPage />)} />
        <Route path="/distributed-consistency" element={loading(<DistributedConsistencyPage />)} />
        <Route path="/visualization-and-analytics" element={loading(<AnalyticsPage />)} />
        <Route path="/developer-ecosystem" element={loading(<DeveloperToolsPage />)} />
        <Route path="*" element={<p>Page not found. Choose a module from the navigation.</p>} />
      </Route>
    </Routes>
  )
}
