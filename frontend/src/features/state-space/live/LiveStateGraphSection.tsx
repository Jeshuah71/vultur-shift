import { useState } from 'react'
import { ErrorState, Spinner } from '../../../components/ui'
import type { ConstraintSet } from '../../../types/stateSpace'
import { ConfigurationGraph } from '../components/ConfigurationGraph'
import { ConfigurationStateTable } from '../components/ConfigurationStateTable'
import { LiveResultBanner } from '../components/LiveResultBanner'
import { NodeDetailsPanel } from '../components/NodeDetailsPanel'
import type { FlagRef } from '../flagRef'
import styles from './LiveStateGraphSection.module.css'
import { usePlanningData } from './usePlanningData'

interface LiveStateGraphSectionProps {
  selectedStateId?: string | null
  onSelectNode?: (id: string) => void
  flagIds: readonly number[]
  flags: readonly FlagRef[]
  constraints: ConstraintSet
  initialStateId: string | null
  targetStateId: string | null
  onSetInitial: (stateId: string) => void
  onSetTarget: (stateId: string) => void
}

/**
 * Backend-connected counterpart to the local preview graph: calls the real
 * POST /api/planning/states and POST /api/planning/graph endpoints
 * (backend/app/planning_router.py) for the current flag selection and
 * constraint declaration, and renders their result through the same
 * ConfigurationGraph/NodeDetailsPanel/ConfigurationStateTable components the
 * preview engine uses — only the data source differs.
 *
 * `constraints` is forwarded to the graph request — F08 now has a real
 * backend route, so the live graph is correctly filtered the same way the
 * Constraints tab's preview graph already was (superseding milestone 2.1's
 * "constraints aren't applied to the live graph" limitation notice, which
 * no longer applies).
 *
 * Set initial/target now sets a REAL canonical backend state id, usable
 * directly by live/LiveSequenceSection.tsx's POST /api/planning/sequences
 * call — F09 also has a real endpoint now, so there is no longer a need to
 * keep these ids preview-only.
 *
 * On error, this renders ErrorState with Retry — it never falls back to the
 * preview engine automatically. Switching data sources is only ever a
 * deliberate action via DataSourceToggle, one level up.
 */
export function LiveStateGraphSection({
  selectedStateId: controlledSelection,
  onSelectNode,
  flagIds,
  flags,
  constraints,
  initialStateId,
  targetStateId,
  onSetInitial,
  onSetTarget,
}: LiveStateGraphSectionProps) {
  const planning = usePlanningData(flagIds, constraints)
  const [localSelection, setLocalSelection] = useState<string | null>(null)
  const selectedStateId = controlledSelection === undefined ? localSelection : controlledSelection
  const selectNode = onSelectNode ?? setLocalSelection

  if (planning.status === 'loading') {
    return <Spinner label="Requesting POST /api/planning/states and /graph…" />
  }
  if (planning.status === 'error') {
    return <ErrorState message={planning.message} onRetry={planning.reload} />
  }

  const { data } = planning
  const effectiveSelected =
    selectedStateId && data.graph.nodes.has(selectedStateId) ? selectedStateId : null
  const effectiveInitial = initialStateId && data.graph.nodes.has(initialStateId) ? initialStateId : null
  const effectiveTarget = targetStateId && data.graph.nodes.has(targetStateId) ? targetStateId : null

  return (
    <div>
      <LiveResultBanner>
        Backend-generated planning output from <code>POST /api/planning/graph</code>. Transitions
        shown are possible one-flag changes, not executed, tested or proven safe.
      </LiveResultBanner>
      <p className={styles.summary}>
        <strong>{data.stateCount}</strong> configurations confirmed by <code>POST /api/planning/states</code>{' '}
        · <strong>{data.nodeCount}</strong> nodes / <strong>{data.edgeCount}</strong> directed edges from{' '}
        <code>POST /api/planning/graph</code>.
      </p>

      <div className={styles.layout}>
        <ConfigurationGraph
          graph={data.graph}
          selectedStateId={effectiveSelected}
          initialStateId={effectiveInitial}
          targetStateId={effectiveTarget}
          onSelectNode={selectNode}
        />
        <NodeDetailsPanel graph={data.graph} flags={flags} selectedStateId={effectiveSelected} />
      </div>

      <ConfigurationStateTable
        states={[...data.graph.nodes.values()]}
        flags={flags}
        initialStateId={effectiveInitial}
        targetStateId={effectiveTarget}
        onSetInitial={onSetInitial}
        onSetTarget={onSetTarget}
      />
    </div>
  )
}
