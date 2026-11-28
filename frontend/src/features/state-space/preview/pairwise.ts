import { MAX_CASES, type ConfigurationState, type PairInteraction, type PairwiseCoverage, type PairwiseResult } from '../../../types/stateSpace'
import { generatePreviewStates, StateSpaceValidationError } from './stateGeneration'

function pairKey(pair: PairInteraction): string {
  const [[idA, valueA], [idB, valueB]] = pair
  return `${idA}:${valueA ? 1 : 0}|${idB}:${valueB ? 1 : 0}`
}

function statePairs(state: ConfigurationState): PairInteraction[] {
  const pairs: PairInteraction[] = []
  for (let left = 0; left < state.assignments.length; left++) {
    for (let right = left + 1; right < state.assignments.length; right++) {
      pairs.push([state.assignments[left]!, state.assignments[right]!])
    }
  }
  return pairs
}

/**
 * Client-side preview mirror of F07's independent verifier
 * (backend/app/pairwise_coverage.py). Always recomputes from the actual
 * selected states, the same way the backend never trusts the greedy
 * selector's own bookkeeping.
 *
 * Mirrors the backend's real signature deliberately: it takes the full
 * flag selection and an optional `includedStateIds` filter, and always
 * iterates the complete Boolean space internally (`generatePreviewStates`)
 * rather than accepting an already-filtered candidate array. An earlier
 * version took a pre-filtered array and inferred `exhaustiveStateCount`
 * from its first element — when zero states passed the filter (e.g. two
 * contradictory F08 constraints), that collapsed to 2^0=1 regardless of
 * how many flags were actually selected. Always deriving the full space
 * from flagIds keeps exhaustiveStateCount correct even when nothing is feasible.
 */
export function verifyPreviewCoverage(
  flagIds: readonly number[],
  selectedStateIds: ReadonlySet<string>,
  includedStateIds?: ReadonlySet<string>,
): PairwiseCoverage {
  const allStates = generatePreviewStates(flagIds)
  const required = new Map<string, PairInteraction>()
  const covered = new Map<string, PairInteraction>()
  let feasibleStateCount = 0

  for (const state of allStates) {
    if (includedStateIds && !includedStateIds.has(state.stateId)) continue
    feasibleStateCount++

    const selected = selectedStateIds.has(state.stateId)
    for (const pair of statePairs(state)) {
      const key = pairKey(pair)
      required.set(key, pair)
      if (selected) covered.set(key, pair)
    }
  }

  const uncovered = [...required.entries()]
    .filter(([key]) => !covered.has(key))
    .map(([, pair]) => pair)

  const exhaustiveStateCount = allStates.length

  return {
    exhaustiveStateCount,
    feasibleStateCount,
    selectedStateCount: selectedStateIds.size,
    requiredPairs: [...required.values()],
    coveredPairs: [...covered.values()],
    uncoveredPairs: uncovered,
    coveragePercentage: required.size === 0 ? null : (100 * covered.size) / required.size,
    reductionPercentage:
      exhaustiveStateCount === 0
        ? 0
        : (100 * (exhaustiveStateCount - selectedStateIds.size)) / exhaustiveStateCount,
    feasibleReductionPercentage:
      feasibleStateCount === 0
        ? null
        : (100 * (feasibleStateCount - selectedStateIds.size)) / feasibleStateCount,
  }
}

/**
 * Client-side preview mirror of F07's greedy set-cover selector
 * (backend/app/pairwise_generator.py). Deterministic and bounded the same
 * way: ties break toward the earliest candidate (stable iteration order),
 * and optimality is never claimed.
 */
export function generatePreviewPairwiseSuite(
  flagIds: readonly number[],
  maxSelectedStates = MAX_CASES,
  includedStateIds?: ReadonlySet<string>,
): PairwiseResult {
  const allStates = generatePreviewStates(flagIds)
  const candidates = includedStateIds
    ? allStates.filter((state) => includedStateIds.has(state.stateId))
    : allStates

  if (flagIds.length < 2) {
    if (candidates.length > maxSelectedStates) {
      throw new StateSpaceValidationError('Selected-state budget cannot cover feasible states')
    }
    const selectedIds = new Set(candidates.map((state) => state.stateId))
    return {
      selectedStates: candidates,
      coverage: verifyPreviewCoverage(flagIds, selectedIds, includedStateIds),
      algorithm: 'deterministic_greedy_set_cover',
      optimality: 'not_proven',
    }
  }

  const pairSets = candidates.map((state) => new Set(statePairs(state).map(pairKey)))
  const requiredKeys = new Set<string>()
  pairSets.forEach((set) => set.forEach((key) => requiredKeys.add(key)))

  const remaining = candidates.map((_, index) => index)
  const selectedIndices: number[] = []
  const uncovered = new Set(requiredKeys)

  while (uncovered.size > 0) {
    if (selectedIndices.length >= maxSelectedStates) {
      throw new StateSpaceValidationError('Selected-state budget cannot complete coverage')
    }

    let bestIndex: number | null = null
    let bestGain = 0

    for (const index of remaining) {
      let gain = 0
      for (const key of pairSets[index]!) {
        if (uncovered.has(key)) gain++
      }
      if (gain > bestGain) {
        bestIndex = index
        bestGain = gain
      }
    }

    if (bestIndex === null) {
      // Every remaining candidate covers nothing new: should be unreachable
      // for a Boolean space, but fail loudly rather than loop forever.
      throw new StateSpaceValidationError('No candidate covers the remaining interactions')
    }

    selectedIndices.push(bestIndex)
    for (const key of pairSets[bestIndex]!) uncovered.delete(key)
    remaining.splice(remaining.indexOf(bestIndex), 1)
  }

  const selectedStates = selectedIndices.map((index) => candidates[index]!)
  const selectedIds = new Set(selectedStates.map((state) => state.stateId))
  const coverage = verifyPreviewCoverage(flagIds, selectedIds, includedStateIds)

  if (coverage.uncoveredPairs.length > 0) {
    throw new StateSpaceValidationError('Independent pairwise verification failed')
  }

  return {
    selectedStates,
    coverage,
    algorithm: 'deterministic_greedy_set_cover',
    optimality: 'not_proven',
  }
}
