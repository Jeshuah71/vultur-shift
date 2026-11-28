import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import { Layout } from './app/Layout'
import { modules } from './app/modules'
import { Spinner } from './components/ui'
import { ConnectionStudioLayout } from './features/connection-studio/ConnectionStudioLayout'
import { InstanceConnectorPage } from './features/connection/InstanceConnectorPage'
import { CompatibilityCheckPage } from './features/compatibility/CompatibilityCheckPage'
import { EnvironmentExplorerPage } from './features/environments/EnvironmentExplorerPage'
import { OverviewPage } from './features/overview/OverviewPage'
import { PlaceholderPage } from './features/placeholder/PlaceholderPage'
import { TargetRegistrationPage } from './features/targets/TargetRegistrationPage'

// @xyflow/react (~180KB gzipped) is only needed by this one page; lazy
// loading it keeps that cost out of every other route's initial bundle.
const StateSpaceExplorerPage = lazy(() =>
  import('./features/state-space/StateSpaceExplorerPage').then((module) => ({
    default: module.StateSpaceExplorerPage,
  })),
)

const unavailableModules = modules.filter((mod) => !mod.available)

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

        {/* Every other module is a declared navigation target per the
            assignment, but renders an explicit placeholder rather than
            implying F05-F40 are built. */}
        {unavailableModules.map((mod) => (
          <Route key={mod.id} path={mod.path} element={<PlaceholderPage module={mod} />} />
        ))}
      </Route>
    </Routes>
  )
}
