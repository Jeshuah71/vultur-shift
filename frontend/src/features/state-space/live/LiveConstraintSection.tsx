import { ErrorState, Spinner } from '../../../components/ui'
import type { ConstraintSet } from '../../../types/stateSpace'
import { ConstraintResultSummary } from '../components/ConstraintResultSummary'
import { LiveResultBanner } from '../components/LiveResultBanner'
import { usePlanningConstraints } from './usePlanningConstraints'

interface LiveConstraintSectionProps {
  flagIds: readonly number[]
  constraints: ConstraintSet
}

/**
 * F08 Constraint Engine, backend-connected: POST /api/planning/constraints
 * (backend/app/planning_router.py), rendered through the same
 * ConstraintResultSummary the local preview uses. The rule-editing UI
 * itself (ConstraintBuilder) stays identical regardless of data source —
 * only this evaluation-result section differs.
 */
export function LiveConstraintSection({ flagIds, constraints }: LiveConstraintSectionProps) {
  const planning = usePlanningConstraints(flagIds, constraints)

  if (planning.status === 'loading') {
    return <Spinner label="Requesting POST /api/planning/constraints…" />
  }
  if (planning.status === 'error') {
    return <ErrorState message={planning.message} onRetry={planning.reload} />
  }

  return (
    <div>
      <LiveResultBanner>
        Backend-generated — real F08 output from <code>POST /api/planning/constraints</code>. This is
        mathematical feasibility, not execution evidence.
      </LiveResultBanner>
      <ConstraintResultSummary result={planning.data} />
    </div>
  )
}
