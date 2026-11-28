import { describe, expect, it } from 'vitest'
import { buildPreviewGraph } from './graphBuilder'

describe('buildPreviewGraph', () => {
  // Verified cases from docs/ALGORITHMS.md's F06 section: an unconstrained
  // n-dimensional Boolean hypercube has 2^n nodes and n*2^n directed edges.
  it.each([
    [1, 2, 2],
    [2, 4, 8],
    [3, 8, 24],
    [6, 64, 384],
  ])('for %i flags, builds %i nodes and %i edges', (flagCount, expectedNodes, expectedEdges) => {
    const flagIds = Array.from({ length: flagCount }, (_, i) => i + 1)
    const graph = buildPreviewGraph(flagIds)

    expect(graph.nodes.size).toBe(expectedNodes)
    const edgeCount = [...graph.adjacency.values()].reduce((sum, edges) => sum + edges.length, 0)
    expect(edgeCount).toBe(expectedEdges)
  })

  it('marks every transition as "possible", never a tested outcome', () => {
    const graph = buildPreviewGraph([1, 2])
    for (const edges of graph.adjacency.values()) {
      for (const edge of edges) {
        expect(edge.status).toBe('possible')
      }
    }
  })

  it('every edge changes exactly one flag (Hamming distance one)', () => {
    const graph = buildPreviewGraph([1, 2, 3])
    for (const [sourceId, edges] of graph.adjacency) {
      const source = graph.nodes.get(sourceId)!
      for (const edge of edges) {
        const target = graph.nodes.get(edge.targetId)!
        const sourceValues = new Map(source.assignments)
        const differences = target.assignments.filter(([id, value]) => sourceValues.get(id) !== value)
        expect(differences).toHaveLength(1)
        expect(differences[0]![0]).toBe(edge.flagId)
      }
    }
  })

  it('restricts nodes to an included-state subset without inventing new ones', () => {
    const fullGraph = buildPreviewGraph([1, 2])
    const oneStateId = [...fullGraph.nodes.keys()][0]!
    const restricted = buildPreviewGraph([1, 2], new Set([oneStateId]))

    expect(restricted.nodes.size).toBe(1)
    expect(restricted.adjacency.get(oneStateId)).toEqual([])
  })

  it('zero selected flags retains one empty state with no edges', () => {
    const graph = buildPreviewGraph([])
    expect(graph.nodes.size).toBe(1)
    const [onlyNodeId] = graph.nodes.keys()
    expect(graph.adjacency.get(onlyNodeId!)).toEqual([])
  })
})
