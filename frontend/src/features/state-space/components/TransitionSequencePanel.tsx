import { useMemo } from 'react'
import { Badge, ErrorState } from '../../../components/ui'
import type { StateGraph } from '../../../types/stateSpace'
import { flagLabel, type FlagRef } from '../flagRef'
import { generatePreviewSequences } from '../preview/sequences'
import { StateSpaceValidationError } from '../preview/stateGeneration'
import styles from './TransitionSequencePanel.module.css'

interface TransitionSequencePanelProps {
  graph: StateGraph
  flags: readonly FlagRef[]
  initialStateId: string | null
  targetStateId: string | null
}

/**
 * Mirrors F09 (backend/app/sequence_generator.py): every order of the flags
 * that differ between the chosen initial and target state, each one a
 * "candidate" — generated, never executed. Order sensitivity (F11) is a
 * separate, unimplemented feature: this view only enumerates candidates, it
 * does not claim any order was run or behaves differently at runtime.
 */
export function TransitionSequencePanel({
  graph,
  flags,
  initialStateId,
  targetStateId,
}: TransitionSequencePanelProps) {
  const result = useMemo(() => {
    if (!initialStateId || !targetStateId) return null
    try {
      return { ok: true as const, value: generatePreviewSequences(graph, initialStateId, targetStateId) }
    } catch (error) {
      if (error instanceof StateSpaceValidationError) {
        return { ok: false as const, message: error.message }
      }
      throw error
    }
  }, [graph, initialStateId, targetStateId])

  if (!initialStateId || !targetStateId) {
    return (
      <p>
        Pick an initial and a target state in the state table (or graph) to generate candidate
        transition orders between them.
      </p>
    )
  }

  if (!result) return null
  if (!result.ok) return <ErrorState message={result.message} />

  const { value } = result

  return (
    <div>
      <p>
        {/* "generated" means a candidate permutation existed, never that
            anything executed — always "neutral", never "passed". */}
        Status: <Badge tone="neutral">{value.status}</Badge> ·{' '}
        {value.candidateOrderCount} candidate order(s), {value.blockedOrderCount} blocked,{' '}
        {value.sequences.length} reached the target.
      </p>

      {value.sequences.map((sequence) => (
        <div key={sequence.sequenceId} className={styles.sequence}>
          <Badge tone="untested">{sequence.status}</Badge>
          <div className={styles.steps}>
            <code>{sequence.initialStateId.replace('preview-state-', '')}</code>
            {sequence.transitions.map((transition) => (
              <span key={transition.targetId + transition.flagId}>
                <span className={styles.arrow}>→</span>{' '}
                {flagLabel(flags, transition.flagId)}={transition.newValue ? 'on' : 'off'}
              </span>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
