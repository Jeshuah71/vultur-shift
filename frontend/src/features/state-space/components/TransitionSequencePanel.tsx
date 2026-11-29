import { useMemo } from 'react'
import { ErrorState } from '../../../components/ui'
import type { StateGraph } from '../../../types/stateSpace'
import type { FlagRef } from '../flagRef'
import { generatePreviewSequences } from '../preview/sequences'
import { StateSpaceValidationError } from '../preview/stateGeneration'
import { SequenceResultView } from './SequenceResultView'

interface TransitionSequencePanelProps {
  graph: StateGraph
  flags: readonly FlagRef[]
  initialStateId: string | null
  targetStateId: string | null
}

/**
 * Local-preview counterpart to live/LiveSequenceSection.tsx. Mirrors F09
 * (backend/app/sequence_generator.py): every order of the flags that differ
 * between the chosen initial and target state, each one a "candidate" —
 * generated, never executed. Order sensitivity (F11) is a separate,
 * unimplemented feature: this view only enumerates candidates, it does not
 * claim any order was run or behaves differently at runtime.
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

  return <SequenceResultView result={result.value} flags={flags} />
}
