import { describe, expect, it } from 'vitest'
import { buildPreviewGraph } from './graphBuilder'
import { generatePreviewSequences } from './sequences'
import { StateSpaceValidationError } from './stateGeneration'

describe('generatePreviewSequences', () => {
  it('generates k! candidate orders for k differing flags, all reaching the target', () => {
    const graph = buildPreviewGraph([1, 2, 3])
    const [initialId] = graph.nodes.keys()
    const allOffState = [...graph.nodes.values()].find((s) => s.assignments.every(([, v]) => !v))!
    const allOnState = [...graph.nodes.values()].find((s) => s.assignments.every(([, v]) => v))!

    const result = generatePreviewSequences(graph, allOffState.stateId, allOnState.stateId)

    expect(result.candidateOrderCount).toBe(6) // 3! orders of 3 differing flags
    expect(result.sequences).toHaveLength(6)
    expect(result.blockedOrderCount).toBe(0)
    expect(result.status).toBe('generated')
    for (const sequence of result.sequences) {
      expect(sequence.targetStateId).toBe(allOnState.stateId)
      expect(sequence.status).toBe('candidate')
    }
    void initialId
  })

  it('returns one zero-transition "unchanged" plan for identical endpoints', () => {
    const graph = buildPreviewGraph([1, 2])
    const [stateId] = graph.nodes.keys()
    const result = generatePreviewSequences(graph, stateId!, stateId!)

    expect(result.sequences).toHaveLength(1)
    expect(result.sequences[0]!.transitions).toHaveLength(0)
    expect(result.status).toBe('unchanged')
  })

  it('blocks orders whose intermediate node was excluded from the graph', () => {
    const fullGraph = buildPreviewGraph([1, 2])
    const allStates = [...fullGraph.nodes.values()]
    const start = allStates.find((s) => s.assignments.every(([, v]) => !v))!
    const end = allStates.find((s) => s.assignments.every(([, v]) => v))!
    // Exclude every state except start and end: both single-flip
    // intermediates are gone, so neither order of the 2 differing flags
    // can reach the target without a missing edge.
    const restricted = buildPreviewGraph([1, 2], new Set([start.stateId, end.stateId]))

    const result = generatePreviewSequences(restricted, start.stateId, end.stateId)

    expect(result.sequences).toHaveLength(0)
    expect(result.blockedOrderCount).toBe(2)
    expect(result.status).toBe('no_monotonic_path')
  })

  it('throws when an endpoint is not part of the graph', () => {
    const graph = buildPreviewGraph([1, 2])
    expect(() => generatePreviewSequences(graph, 'preview-state-missing', 'preview-state-missing-2')).toThrow(
      StateSpaceValidationError,
    )
  })
})
