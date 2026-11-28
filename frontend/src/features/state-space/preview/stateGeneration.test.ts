import { describe, expect, it } from 'vitest'
import { generatePreviewStates, StateSpaceValidationError } from './stateGeneration'

describe('generatePreviewStates', () => {
  it('generates 2^n states with unique ids for n flags', () => {
    const states = generatePreviewStates([1, 2, 3])
    expect(states).toHaveLength(8)
    expect(new Set(states.map((s) => s.stateId)).size).toBe(8)
  })

  it('produces exactly one empty configuration for zero flags', () => {
    expect(generatePreviewStates([])).toHaveLength(1)
  })

  it('is deterministic and order-independent on flag input order', () => {
    const a = generatePreviewStates([3, 1, 2])
    const b = generatePreviewStates([1, 2, 3])
    expect(a.map((s) => s.stateId).sort()).toEqual(b.map((s) => s.stateId).sort())
  })

  it('rejects more than MAX_FLAGS flags', () => {
    const flags = Array.from({ length: 11 }, (_, i) => i + 1)
    expect(() => generatePreviewStates(flags)).toThrow(StateSpaceValidationError)
  })

  it('rejects duplicate flag identifiers', () => {
    expect(() => generatePreviewStates([1, 1])).toThrow(StateSpaceValidationError)
  })

  it('never produces a state id matching the real backend fingerprint format', () => {
    // Guards against ever reusing the backend's "state-v1-<sha256>" shape for
    // locally simulated data, which could be mistaken for genuine evidence.
    const states = generatePreviewStates([1, 2])
    for (const state of states) {
      expect(state.stateId).toMatch(/^preview-state-/)
      expect(state.stateId).not.toMatch(/^state-v1-[0-9a-f]{64}$/)
    }
  })
})
