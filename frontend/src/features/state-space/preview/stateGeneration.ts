import { MAX_CASES, MAX_FLAGS, type ConfigurationState } from '../../../types/stateSpace'

/**
 * Client-side preview mirror of F05 (backend/app/state_generator.py).
 *
 * This enumerates the same Boolean product the backend's
 * BooleanStateSpace/itertools.product does, with the same MAX_FLAGS/MAX_CASES
 * ceilings, so the rest of the UI has real interactive data to render before
 * any backend route exists. It intentionally does NOT reproduce the
 * backend's SHA-256 state-id scheme: ids here are prefixed "preview-" and are
 * human-readable, so they can never be mistaken for a genuine backend
 * fingerprint if this preview data were ever logged or compared by hand.
 *
 * This module is a *preview*, not a reference implementation: do not import
 * it as if its output were authoritative test evidence (see
 * PREVIEW_DISCLAIMER.ts, shown wherever this data is rendered).
 */

export class StateSpaceValidationError extends Error {}

function previewStateId(assignments: ReadonlyArray<readonly [number, boolean]>): string {
  return `preview-state-${assignments.map(([id, value]) => `${id}:${value ? 1 : 0}`).join('_')}`
}

export function generatePreviewStates(flagIds: readonly number[]): ConfigurationState[] {
  if (flagIds.length > MAX_FLAGS) {
    throw new StateSpaceValidationError(`Too many selected flags (max ${MAX_FLAGS})`)
  }
  if (new Set(flagIds).size !== flagIds.length) {
    throw new StateSpaceValidationError('Duplicate flag identifiers are not allowed')
  }

  const sortedIds = [...flagIds].sort((a, b) => a - b)
  const stateCount = 2 ** sortedIds.length

  if (stateCount > MAX_CASES) {
    throw new StateSpaceValidationError(`State space exceeds the case budget (max ${MAX_CASES})`)
  }

  const states: ConfigurationState[] = []

  // Enumerate every Boolean combination in the same order as
  // itertools.product((False, True), repeat=n): false before true, most
  // significant position first — this keeps preview ordering visually
  // consistent with the backend's documented enumeration order.
  for (let code = 0; code < stateCount; code++) {
    const assignments: Array<readonly [number, boolean]> = sortedIds.map((flagId, index) => {
      const bitPosition = sortedIds.length - 1 - index
      const value = ((code >> bitPosition) & 1) === 1
      return [flagId, value] as const
    })
    states.push({ stateId: previewStateId(assignments), assignments })
  }

  return states
}
