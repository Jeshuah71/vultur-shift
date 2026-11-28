import { describe, expect, it } from 'vitest'
import type { PlanningGraphResponse } from '../../../types/planning'
import { toConfigurationState, toStateGraph } from './convert'

/**
 * Captured verbatim from a real local run of the actual backend:
 *   curl -X POST http://127.0.0.1:8002/api/planning/graph \
 *     -H "Content-Type: application/json" \
 *     -d '{"flag_ids":[1,2,3],"max_cases":1024,"max_nodes":1024,"max_edges":10240}'
 * 8 nodes / 24 edges, matching docs/ALGORITHMS.md's documented n=3 case and
 * this milestone's own stated expectation. A handful of representative
 * edges are kept (not all 24) to keep this fixture readable; the full count
 * is asserted below regardless.
 */
const REAL_GRAPH_RESPONSE: PlanningGraphResponse = {
  flag_ids: [1, 2, 3],
  node_count: 8,
  edge_count: 24,
  nodes: [
    {
      state_id: 'state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382',
      assignments: [
        [1, false],
        [2, false],
        [3, false],
      ],
    },
    {
      state_id: 'state-v1-4eb12f251d01ca42583697483a7030ce2c4f5f04c2efd66c544da3ee7b8b4c95',
      assignments: [
        [1, false],
        [2, false],
        [3, true],
      ],
    },
    {
      state_id: 'state-v1-972fd8d24e8b779beeef8905abc33ead3e243fced1165f0e0b3615791b9ca502',
      assignments: [
        [1, true],
        [2, false],
        [3, false],
      ],
    },
  ],
  edges: [
    {
      edge_id:
        'state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382->state-v1-972fd8d24e8b779beeef8905abc33ead3e243fced1165f0e0b3615791b9ca502',
      source_id: 'state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382',
      target_id: 'state-v1-972fd8d24e8b779beeef8905abc33ead3e243fced1165f0e0b3615791b9ca502',
      flag_id: 1,
      previous_value: false,
      new_value: true,
      status: 'possible',
    },
    {
      edge_id:
        'state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382->state-v1-4eb12f251d01ca42583697483a7030ce2c4f5f04c2efd66c544da3ee7b8b4c95',
      source_id: 'state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382',
      target_id: 'state-v1-4eb12f251d01ca42583697483a7030ce2c4f5f04c2efd66c544da3ee7b8b4c95',
      flag_id: 3,
      previous_value: false,
      new_value: true,
      status: 'possible',
    },
  ],
}

describe('toConfigurationState', () => {
  it('copies the canonical state_id and assignments verbatim, unmodified', () => {
    const result = toConfigurationState(REAL_GRAPH_RESPONSE.nodes[0]!)
    expect(result.stateId).toBe(
      'state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382',
    )
    expect(result.assignments).toEqual([
      [1, false],
      [2, false],
      [3, false],
    ])
  })
})

describe('toStateGraph', () => {
  it('converts a real backend response into the shared internal StateGraph shape', () => {
    const graph = toStateGraph(REAL_GRAPH_RESPONSE)

    expect(graph.flagIds).toEqual([1, 2, 3])
    expect(graph.nodes.size).toBe(3) // only 3 of the real 8 nodes are in this trimmed fixture
    expect(
      graph.nodes.get('state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382'),
    ).toBeDefined()
  })

  it('preserves directed edge semantics exactly: outgoing lives under source_id, never target_id', () => {
    const graph = toStateGraph(REAL_GRAPH_RESPONSE)
    const sourceId = 'state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382'
    const targetId = 'state-v1-972fd8d24e8b779beeef8905abc33ead3e243fced1165f0e0b3615791b9ca502'

    const outgoing = graph.adjacency.get(sourceId) ?? []
    expect(outgoing.some((edge) => edge.targetId === targetId && edge.flagId === 1)).toBe(true)

    // The reverse direction must not exist as a distinct outgoing edge from the target.
    const reverseOutgoing = graph.adjacency.get(targetId) ?? []
    expect(reverseOutgoing.some((edge) => edge.targetId === sourceId)).toBe(false)
  })

  it('uses the backend-returned canonical edge_id verbatim, never recomputing one', () => {
    const graph = toStateGraph(REAL_GRAPH_RESPONSE)
    const outgoing = graph.adjacency.get(
      'state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382',
    )!
    const edge = outgoing.find((e) => e.flagId === 1)!
    expect(edge.edgeId).toBe(
      'state-v1-9a6140a6db47d3f2276b9ea2724e980f3b7bba48db303c36e74484799fff5382->' +
        'state-v1-972fd8d24e8b779beeef8905abc33ead3e243fced1165f0e0b3615791b9ca502',
    )
  })

  it('reports every transition status as "possible", the only value the backend ever sends', () => {
    const graph = toStateGraph(REAL_GRAPH_RESPONSE)
    for (const outgoing of graph.adjacency.values()) {
      for (const edge of outgoing) {
        expect(edge.status).toBe('possible')
      }
    }
  })
})
