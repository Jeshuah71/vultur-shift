import { describe, expect, it } from 'vitest'
import { evaluatePreviewConstraints } from './constraints'
import { generatePreviewPairwiseSuite } from './pairwise'
import { StateSpaceValidationError } from './stateGeneration'
import type { ConstraintSet } from '../../../types/stateSpace'

describe('evaluatePreviewConstraints', () => {
  it('with no rules, every state is feasible', () => {
    const result = evaluatePreviewConstraints([1, 2], { rules: [] })
    expect(result.feasibleStateIds.size).toBe(4)
    expect(result.impossiblePairs).toHaveLength(0)
  })

  it('a rule is violated only when every one of its conditions matches (conjunction, not disjunction)', () => {
    const constraints: ConstraintSet = {
      rules: [{ ruleId: 'mutex', kind: 'forbid', conditions: [{ flagId: 1, value: true }, { flagId: 2, value: true }] }],
    }
    const result = evaluatePreviewConstraints([1, 2], constraints)

    // Of the 4 Boolean states, exactly one has both flags true (forbidden).
    expect(result.feasibleStateIds.size).toBe(3)
    const rejected = result.evaluations.filter((row) => !row.isValid)
    expect(rejected).toHaveLength(1)
    expect(rejected[0]!.violatedConstraints).toEqual(['mutex'])
    expect(rejected[0]!.state.assignments).toEqual([
      [1, true],
      [2, true],
    ])
  })

  it('retains rejected states in evaluations rather than discarding them', () => {
    const constraints: ConstraintSet = {
      rules: [{ ruleId: 'forbid-all', kind: 'forbid', conditions: [{ flagId: 1, value: true }] }],
    }
    const result = evaluatePreviewConstraints([1], constraints)
    expect(result.evaluations).toHaveLength(2)
    expect(result.feasibleStateIds.size).toBe(1)
  })

  it('contradictory rules can reject every state', () => {
    const constraints: ConstraintSet = {
      rules: [
        { ruleId: 'forbid-true', kind: 'forbid', conditions: [{ flagId: 1, value: true }] },
        { ruleId: 'forbid-false', kind: 'forbid', conditions: [{ flagId: 1, value: false }] },
      ],
    }
    const result = evaluatePreviewConstraints([1], constraints)
    expect(result.feasibleStateIds.size).toBe(0)
  })

  it('rejects more than MAX_CONSTRAINTS rules even if the caller did not check first', () => {
    const rules = Array.from({ length: 33 }, (_, i) => ({
      ruleId: `rule-${i}`,
      kind: 'forbid' as const,
      conditions: [{ flagId: 1, value: true }],
    }))
    expect(() => evaluatePreviewConstraints([1], { rules })).toThrow(StateSpaceValidationError)
  })

  it('rejects duplicate rule ids even if the caller did not check first', () => {
    const constraints: ConstraintSet = {
      rules: [
        { ruleId: 'dup', kind: 'forbid', conditions: [{ flagId: 1, value: true }] },
        { ruleId: 'dup', kind: 'forbid', conditions: [{ flagId: 2, value: true }] },
      ],
    }
    expect(() => evaluatePreviewConstraints([1, 2], constraints)).toThrow(StateSpaceValidationError)
  })

  it(
    'feeding an all-rejected feasible set into the pairwise suite reports the correct ' +
      'exhaustiveStateCount, not a collapsed value — the exact Constraints-tab-to-' +
      'Pairwise-tab path the page composes',
    () => {
      const constraints: ConstraintSet = {
        rules: [
          { ruleId: 'forbid-true', kind: 'forbid', conditions: [{ flagId: 1, value: true }] },
          { ruleId: 'forbid-false', kind: 'forbid', conditions: [{ flagId: 1, value: false }] },
        ],
      }
      const constraintResult = evaluatePreviewConstraints([1, 2], constraints)
      expect(constraintResult.feasibleStateIds.size).toBe(0)

      const pairwiseResult = generatePreviewPairwiseSuite([1, 2], undefined, constraintResult.feasibleStateIds)
      expect(pairwiseResult.coverage.exhaustiveStateCount).toBe(4)
      expect(pairwiseResult.coverage.feasibleStateCount).toBe(0)
      expect(pairwiseResult.coverage.reductionPercentage).toBe(100)
    },
  )
})
