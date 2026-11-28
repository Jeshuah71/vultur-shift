import {
  MAX_CONDITIONS_PER_RULE,
  MAX_CONSTRAINTS,
  type ConstraintResult,
  type ConstraintSet,
  type StateValidation,
} from '../../../types/stateSpace'
import { generatePreviewStates, StateSpaceValidationError } from './stateGeneration'
import { verifyPreviewCoverage } from './pairwise'

/**
 * Mirrors backend/app/constraint_models.py's ConstraintSet validators.
 * ConstraintBuilder.tsx already enforces these interactively, but this
 * function must not silently accept an invalid set if ever called directly
 * (another caller, a test, or the eventual swap to a real backend route) —
 * the backend itself never trusts a caller to have validated first.
 */
function validateConstraintSet(constraints: ConstraintSet): void {
  if (constraints.rules.length > MAX_CONSTRAINTS) {
    throw new StateSpaceValidationError(`Cannot exceed ${MAX_CONSTRAINTS} rules`)
  }

  const ruleIds = new Set<string>()
  const definitions = new Set<string>()

  for (const rule of constraints.rules) {
    if (ruleIds.has(rule.ruleId)) {
      throw new StateSpaceValidationError('Rule identifiers must be unique')
    }
    ruleIds.add(rule.ruleId)

    if (rule.conditions.length === 0 || rule.conditions.length > MAX_CONDITIONS_PER_RULE) {
      throw new StateSpaceValidationError(
        `A rule must have between 1 and ${MAX_CONDITIONS_PER_RULE} conditions`,
      )
    }

    const flagIds = rule.conditions.map((condition) => condition.flagId)
    if (new Set(flagIds).size !== flagIds.length) {
      throw new StateSpaceValidationError('A rule cannot repeat a flag identifier')
    }

    const definition = [...rule.conditions]
      .sort((a, b) => a.flagId - b.flagId)
      .map((condition) => `${condition.flagId}:${condition.value ? 1 : 0}`)
      .join(',')
    if (definitions.has(definition)) {
      throw new StateSpaceValidationError('Duplicate constraint definitions are not allowed')
    }
    definitions.add(definition)
  }
}

/**
 * Client-side preview mirror of F08 (backend/app/constraint_engine.py). A
 * rule fails ("is violated") exactly when every one of its conditions
 * matches the state — the same forbidden-conjunction semantics as the
 * backend, not an arbitrary expression evaluator.
 */
export function evaluatePreviewConstraints(
  flagIds: readonly number[],
  constraints: ConstraintSet,
): ConstraintResult {
  validateConstraintSet(constraints)
  const states = generatePreviewStates(flagIds)

  const evaluations: StateValidation[] = states.map((state) => {
    const values = new Map(state.assignments)
    const satisfied: string[] = []
    const violated: string[] = []

    for (const rule of constraints.rules) {
      const matchesForbidden = rule.conditions.every(
        (condition) => values.get(condition.flagId) === condition.value,
      )
      if (matchesForbidden) violated.push(rule.ruleId)
      else satisfied.push(rule.ruleId)
    }

    return {
      state,
      satisfiedConstraints: satisfied,
      violatedConstraints: violated,
      isValid: violated.length === 0,
    }
  })

  const feasibleStateIds = new Set(
    evaluations.filter((row) => row.isValid).map((row) => row.state.stateId),
  )

  const unrestricted = verifyPreviewCoverage(flagIds, new Set())
  const feasible = verifyPreviewCoverage(flagIds, new Set(), feasibleStateIds)

  const feasibleKeys = new Set(feasible.requiredPairs.map(([a, b]) => `${a[0]}:${a[1]}|${b[0]}:${b[1]}`))
  const impossiblePairs = unrestricted.requiredPairs.filter(
    ([a, b]) => !feasibleKeys.has(`${a[0]}:${a[1]}|${b[0]}:${b[1]}`),
  )

  return {
    evaluations,
    feasibleStateIds,
    feasiblePairs: feasible.requiredPairs,
    impossiblePairs,
  }
}
