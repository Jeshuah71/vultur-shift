import { useState } from 'react'
import { ErrorState, Spinner } from '../../../components/ui'
import { ConfigurationGraph } from '../components/ConfigurationGraph'
import { ConfigurationStateTable } from '../components/ConfigurationStateTable'
import { LiveResultBanner } from '../components/LiveResultBanner'
import { NodeDetailsPanel } from '../components/NodeDetailsPanel'
import type { FlagRef } from '../flagRef'
import styles from './LiveStateGraphSection.module.css'
import { usePlanningData } from './usePlanningData'

interface LiveStateGraphSectionProps {
  flagIds: readonly number[]
  flags: readonly FlagRef[]
  /**
   * True when the Constraints tab has at least one rule declared. The real
   * POST /api/planning/graph request never includes a constraints field —
   * F08 has no backend route yet — so the live graph is always the full
   * unconstrained space, unlike the preview graph (which the Constraints
   * tab does filter). Surfacing this explicitly avoids the reasonable
   * assumption that switching to "Live backend" keeps applying rules
   * configured elsewhere on the page.
   */
  constraintsIgnored: boolean
}

/**
 * Backend-connected counterpart to the local preview graph: calls the real
 * POST /api/planning/states and POST /api/planning/graph endpoints
 * (backend/app/planning_router.py) for the current flag selection and
 * renders their result through the same ConfigurationGraph/
 * NodeDetailsPanel/ConfigurationStateTable components the preview engine
 * uses — only the data source differs.
 *
 * No "Set initial/target" actions here: F09 Transition Sequences has no
 * backend endpoint yet and always plans over the local preview graph (see
 * StateSpaceExplorerPage.tsx), so this table omits those props entirely
 * rather than wiring a real backend state id into preview-only logic.
 *
 * On error, this renders ErrorState with Retry — it never falls back to the
 * preview engine automatically. Switching data sources is only ever a
 * deliberate action via DataSourceToggle, one level up.
 */
export function LiveStateGraphSection({ flagIds, flags, constraintsIgnored }: LiveStateGraphSectionProps) {
  const planning = usePlanningData(flagIds)
  const [selectedStateId, setSelectedStateId] = useState<string | null>(null)

  if (planning.status === 'loading') {
    return <Spinner label="Requesting POST /api/planning/states and /graph…" />
  }
  if (planning.status === 'error') {
    return <ErrorState message={planning.message} onRetry={planning.reload} />
  }

  const { data } = planning
  const effectiveSelected =
    selectedStateId && data.graph.nodes.has(selectedStateId) ? selectedStateId : null

  return (
    <div>
      <LiveResultBanner />
      <p className={styles.summary}>
        <strong>{data.stateCount}</strong> configurations confirmed by <code>POST /api/planning/states</code>{' '}
        · <strong>{data.nodeCount}</strong> nodes / <strong>{data.edgeCount}</strong> directed edges from{' '}
        <code>POST /api/planning/graph</code>.
      </p>

      {constraintsIgnored && (
        <p className={styles.constraintsNote} role="note">
          Rules declared in the Constraints tab are not applied here — F08 has no backend
          endpoint yet, so this graph is always the full unconstrained space.
        </p>
      )}

      <div className={styles.layout}>
        <ConfigurationGraph
          graph={data.graph}
          selectedStateId={effectiveSelected}
          initialStateId={null}
          targetStateId={null}
          onSelectNode={setSelectedStateId}
        />
        <NodeDetailsPanel graph={data.graph} flags={flags} selectedStateId={effectiveSelected} />
      </div>

      <ConfigurationStateTable states={[...data.graph.nodes.values()]} flags={flags} />
    </div>
  )
}
