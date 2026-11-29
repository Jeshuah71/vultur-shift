import { ErrorState, Spinner } from '../../../components/ui'
import type { ConstraintSet } from '../../../types/stateSpace'
import { LiveResultBanner } from '../components/LiveResultBanner'
import { SequenceResultView } from '../components/SequenceResultView'
import type { FlagRef } from '../flagRef'
import { isCanonicalBackendStateId } from '../stateIdDisplay'
import { usePlanningSequences } from './usePlanningSequences'

interface LiveSequenceSectionProps {
  flagIds: readonly number[]
  flags: readonly FlagRef[]
  constraints: ConstraintSet
  initialStateId: string | null
  targetStateId: string | null
}

function ReadyLiveSequenceSection({
  flagIds,
  flags,
  constraints,
  initialStateId,
  targetStateId,
}: {
  flagIds: readonly number[]
  flags: readonly FlagRef[]
  constraints: ConstraintSet
  initialStateId: string
  targetStateId: string
}) {
  const planning = usePlanningSequences(flagIds, constraints, initialStateId, targetStateId)

  if (planning.status === 'loading') {
    return <Spinner label="Requesting POST /api/planning/sequences…" />
  }
  if (planning.status === 'error') {
    return <ErrorState message={planning.message} onRetry={planning.reload} />
  }

  return (
    <div>
      <LiveResultBanner>
        Backend-generated — real F09 output from <code>POST /api/planning/sequences</code>. These are
        candidate orders, never experimentally validated release paths.
      </LiveResultBanner>
      <SequenceResultView result={planning.data} flags={flags} />
    </div>
  )
}

/**
 * F09 Transition Generator, backend-connected. Only mounts the actual
 * request (ReadyLiveSequenceSection, above) once both state ids are present
 * AND already canonical backend ids (see stateIdDisplay.ts) — the same
 * "mount only when ready" pattern used elsewhere in this app, rather than
 * sending a request the backend's own Pydantic pattern validation would
 * reject with an opaque 422. This matters specifically here because
 * switching Live/Preview mode doesn't clear a previously-picked state id:
 * a preview-mode id (prefixed "preview-state-") would otherwise reach this
 * hook unchanged after switching to Live.
 */
export function LiveSequenceSection({
  flagIds,
  flags,
  constraints,
  initialStateId,
  targetStateId,
}: LiveSequenceSectionProps) {
  const ready =
    initialStateId !== null &&
    targetStateId !== null &&
    isCanonicalBackendStateId(initialStateId) &&
    isCanonicalBackendStateId(targetStateId)

  if (!ready) {
    return (
      <p>
        Pick an initial and a target state from the State Graph tab (in Live backend mode) to
        generate candidate transition orders between them.
      </p>
    )
  }

  return (
    <ReadyLiveSequenceSection
      flagIds={flagIds}
      flags={flags}
      constraints={constraints}
      initialStateId={initialStateId}
      targetStateId={targetStateId}
    />
  )
}
