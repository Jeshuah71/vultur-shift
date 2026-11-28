import { describe, expect, it } from 'vitest'
import { generatePreviewPairwiseSuite, verifyPreviewCoverage } from './pairwise'
import { generatePreviewStates } from './stateGeneration'

describe('generatePreviewPairwiseSuite', () => {
  it('selects a suite whose independently-verified coverage has no uncovered pairs', () => {
    const result = generatePreviewPairwiseSuite([1, 2, 3, 4])
    expect(result.coverage.uncoveredPairs).toHaveLength(0)
    expect(result.algorithm).toBe('deterministic_greedy_set_cover')
    expect(result.optimality).toBe('not_proven')
  })

  it('requires all four configurations for two unconstrained flags', () => {
    const result = generatePreviewPairwiseSuite([1, 2])
    expect(result.selectedStates).toHaveLength(4)
  })

  it('is deterministic across repeated calls', () => {
    const first = generatePreviewPairwiseSuite([1, 2, 3, 4, 5])
    const second = generatePreviewPairwiseSuite([1, 2, 3, 4, 5])
    expect(first.selectedStates.map((s) => s.stateId)).toEqual(second.selectedStates.map((s) => s.stateId))
  })

  it('reports coveragePercentage as null, not a fabricated 100%, when there are no required pairs', () => {
    const result = generatePreviewPairwiseSuite([1])
    expect(result.coverage.requiredPairs).toHaveLength(0)
    expect(result.coverage.coveragePercentage).toBeNull()
  })

  it('restricts candidates to an included-state subset', () => {
    const allStates = generatePreviewStates([1, 2, 3])
    const includedIds = new Set(allStates.slice(0, 4).map((s) => s.stateId))
    const result = generatePreviewPairwiseSuite([1, 2, 3], undefined, includedIds)
    expect(result.coverage.feasibleStateCount).toBe(4)
    for (const state of result.selectedStates) {
      expect(includedIds.has(state.stateId)).toBe(true)
    }
  })
})

describe('verifyPreviewCoverage', () => {
  it('reports full coverage when every feasible state is selected', () => {
    const states = generatePreviewStates([1, 2])
    const allIds = new Set(states.map((s) => s.stateId))
    const coverage = verifyPreviewCoverage([1, 2], allIds)
    expect(coverage.uncoveredPairs).toHaveLength(0)
    expect(coverage.coveragePercentage).toBe(100)
  })

  it('reports partial coverage when some states are unselected', () => {
    const states = generatePreviewStates([1, 2])
    const coverage = verifyPreviewCoverage([1, 2], new Set([states[0]!.stateId]))
    expect(coverage.coveragePercentage).toBeLessThan(100)
  })

  it('reports the correct exhaustiveStateCount even when zero states are feasible', () => {
    // Regression test: an earlier version inferred exhaustiveStateCount from
    // the (possibly empty) filtered candidate array's first element, which
    // collapsed to 2^0=1 whenever every state was excluded — e.g. by two
    // contradictory F08 constraints rejecting the entire space.
    const coverage = verifyPreviewCoverage([1, 2, 3], new Set(), new Set())
    expect(coverage.exhaustiveStateCount).toBe(8)
    expect(coverage.feasibleStateCount).toBe(0)
    expect(coverage.feasibleReductionPercentage).toBeNull()
  })
})
