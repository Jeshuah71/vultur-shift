import { ErrorState, Spinner } from '../../../components/ui'
import type { ConstraintSet } from '../../../types/stateSpace'
import { LiveResultBanner } from '../components/LiveResultBanner'
import { PairwiseCoveragePanel } from '../components/PairwiseCoveragePanel'
import type { FlagRef } from '../flagRef'
import { usePlanningPairwise } from './usePlanningPairwise'

interface LivePairwiseSectionProps {
  flagIds: readonly number[]
  flags: readonly FlagRef[]
  constraints: ConstraintSet
}

/**
 * F07 Pairwise Generator, backend-connected: POST /api/planning/pairwise
 * (backend/app/planning_router.py), rendered through the same
 * PairwiseCoveragePanel the local preview uses. `constraints` restricts the
 * candidate universe exactly as the Constraints tab declares — "ensure
 * graph, pairwise and sequence requests share the same constraint
 * declarations."
 */
export function LivePairwiseSection({ flagIds, flags, constraints }: LivePairwiseSectionProps) {
  const planning = usePlanningPairwise(flagIds, constraints)

  if (planning.status === 'loading') {
    return <Spinner label="Requesting POST /api/planning/pairwise…" />
  }
  if (planning.status === 'error') {
    return <ErrorState message={planning.message} onRetry={planning.reload} />
  }

  return (
    <div>
      <LiveResultBanner>
        Backend-generated — real F07 output from <code>POST /api/planning/pairwise</code>. This is
        independently-verified mathematical coverage, not execution coverage: it does not mean any
        configuration was run.
      </LiveResultBanner>
      <PairwiseCoveragePanel result={planning.data} flags={flags} />
    </div>
  )
}
