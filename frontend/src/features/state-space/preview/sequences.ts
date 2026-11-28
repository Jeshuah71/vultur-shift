import {
  MAX_CANDIDATE_ORDERS,
  MAX_SEQUENCE_LENGTH,
  type CandidateSequence,
  type SequenceGenerationResult,
  type StateGraph,
  type StateTransition,
} from '../../../types/stateSpace'
import { StateSpaceValidationError } from './stateGeneration'

function factorial(n: number): number {
  let result = 1
  for (let i = 2; i <= n; i++) result *= i
  return result
}

/** Heap's algorithm: iterative in-place generation of every permutation. */
function* permutations<T>(items: readonly T[]): Generator<T[]> {
  const array = [...items]
  const n = array.length
  const indices = new Array(n).fill(0)
  yield [...array]

  let i = 0
  while (i < n) {
    if (indices[i] < i) {
      const swapIndex = i % 2 === 0 ? 0 : indices[i]
      ;[array[i], array[swapIndex]] = [array[swapIndex]!, array[i]!]
      yield [...array]
      indices[i]++
      i = 0
    } else {
      indices[i] = 0
      i++
    }
  }
}

function previewSequenceId(initialStateId: string, transitions: readonly StateTransition[]): string {
  const operations = transitions
    .map((t) => `${t.sourceId}>${t.targetId}:${t.flagId}:${t.newValue ? 1 : 0}`)
    .join(',')
  return `preview-sequence-${initialStateId}|${operations}`
}

/**
 * Client-side preview mirror of F09 (backend/app/sequence_generator.py):
 * every order of the flags that differ between initial and target, walked
 * over the (preview) graph's existing edges. An order with no matching edge
 * at some step is "blocked" — the same vocabulary the backend uses, not a
 * frontend invention.
 */
export function generatePreviewSequences(
  graph: StateGraph,
  initialStateId: string,
  targetStateId: string,
  maxSequenceLength = MAX_SEQUENCE_LENGTH,
  maxCandidateOrders = MAX_CANDIDATE_ORDERS,
): SequenceGenerationResult {
  const initial = graph.nodes.get(initialStateId)
  const target = graph.nodes.get(targetStateId)
  if (!initial || !target) {
    throw new StateSpaceValidationError('Initial and target states must exist in the graph')
  }

  const targetValues = new Map(target.assignments)
  const changedFlags = initial.assignments
    .filter(([flagId, value]) => targetValues.get(flagId) !== value)
    .map(([flagId]) => flagId)

  if (changedFlags.length > maxSequenceLength) {
    throw new StateSpaceValidationError('Required changes exceed the sequence-length budget')
  }

  const candidateCount = factorial(changedFlags.length)
  if (candidateCount > maxCandidateOrders) {
    throw new StateSpaceValidationError('Candidate orders exceed the sequence-count budget')
  }

  const outgoingByFlag = new Map<string, Map<number, StateTransition>>()
  for (const [stateId, outgoing] of graph.adjacency) {
    outgoingByFlag.set(stateId, new Map(outgoing.map((edge) => [edge.flagId, edge])))
  }

  const sequences: CandidateSequence[] = []
  let blockedCount = 0

  for (const order of permutations(changedFlags)) {
    let currentId = initialStateId
    const transitions: StateTransition[] = []
    let blocked = false

    for (const flagId of order) {
      const edge = outgoingByFlag.get(currentId)?.get(flagId)
      if (!edge) {
        blockedCount++
        blocked = true
        break
      }
      transitions.push(edge)
      currentId = edge.targetId
    }

    if (!blocked && currentId === targetStateId) {
      sequences.push({
        initialStateId,
        transitions,
        status: 'candidate',
        stateIds: [initialStateId, ...transitions.map((t) => t.targetId)],
        targetStateId: currentId,
        sequenceId: previewSequenceId(initialStateId, transitions),
      })
    }
  }

  return {
    sequences,
    candidateOrderCount: candidateCount,
    blockedOrderCount: blockedCount,
    status: sequences.length === 0 ? 'no_monotonic_path' : sequences[0]!.transitions.length === 0 ? 'unchanged' : 'generated',
  }
}
