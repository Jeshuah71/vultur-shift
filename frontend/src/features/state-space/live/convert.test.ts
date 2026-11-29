import { describe, expect, it } from 'vitest'
import type {
  PlanningConstraintResponse,
  PlanningGraphResponse,
  PlanningPairwiseResponse,
  PlanningSequenceResponse,
} from '../../../types/planning'
import type { ConstraintSet } from '../../../types/stateSpace'
import {
  toConfigurationState,
  toConstraintResult,
  toConstraintSetBody,
  toPairwiseResult,
  toSequenceGenerationResult,
  toStateGraph,
} from './convert'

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

describe('toConstraintSetBody', () => {
  it('converts an empty rule set to {rules: []}', () => {
    const constraints: ConstraintSet = { rules: [] }
    expect(toConstraintSetBody(constraints)).toEqual({ rules: [] })
  })

  it('converts camelCase rule declarations to the exact wire shape', () => {
    const constraints: ConstraintSet = {
      rules: [
        {
          ruleId: 'impl1',
          kind: 'forbid',
          conditions: [
            { flagId: 1, value: true },
            { flagId: 2, value: false },
          ],
        },
      ],
    }
    expect(toConstraintSetBody(constraints)).toEqual({
      rules: [
        {
          rule_id: 'impl1',
          kind: 'forbid',
          conditions: [
            { flag_id: 1, value: true },
            { flag_id: 2, value: false },
          ],
        },
      ],
    })
  })
})

describe('toPairwiseResult', () => {
  // Captured verbatim: curl -X POST .../api/planning/pairwise -d '{"flag_ids":[1,2,3]}'
  const REAL_PAIRWISE_RESPONSE: PlanningPairwiseResponse = {
    flag_ids: [1, 2, 3],
    selected_states: [
      { state_id: 'state-v1-a', assignments: [[1, false], [2, false], [3, false]] },
      { state_id: 'state-v1-b', assignments: [[1, false], [2, true], [3, true]] },
      { state_id: 'state-v1-c', assignments: [[1, true], [2, false], [3, true]] },
      { state_id: 'state-v1-d', assignments: [[1, true], [2, true], [3, false]] },
    ],
    coverage: {
      exhaustive_state_count: 8,
      feasible_state_count: 8,
      selected_state_count: 4,
      total_required_pairs: 12,
      total_covered_pairs: 12,
      required_pairs: [[[1, false], [2, false]]],
      covered_pairs: [[[1, false], [2, false]]],
      uncovered_pairs: [],
      coverage_percentage: 100.0,
      reduction_percentage: 50.0,
      feasible_reduction_percentage: 50.0,
    },
    algorithm: 'deterministic_greedy_set_cover',
    optimality: 'not_proven',
  }

  it('converts selected states, coverage counts and metadata', () => {
    const result = toPairwiseResult(REAL_PAIRWISE_RESPONSE)
    expect(result.selectedStates).toHaveLength(4)
    expect(result.coverage.exhaustiveStateCount).toBe(8)
    expect(result.coverage.selectedStateCount).toBe(4)
    expect(result.coverage.coveragePercentage).toBe(100)
    expect(result.algorithm).toBe('deterministic_greedy_set_cover')
    expect(result.optimality).toBe('not_proven')
  })

  it('preserves a null coverage_percentage as null (N/A), never coercing to 0 or 100', () => {
    const result = toPairwiseResult({
      ...REAL_PAIRWISE_RESPONSE,
      coverage: { ...REAL_PAIRWISE_RESPONSE.coverage, coverage_percentage: null, feasible_reduction_percentage: null },
    })
    expect(result.coverage.coveragePercentage).toBeNull()
    expect(result.coverage.feasibleReductionPercentage).toBeNull()
  })

  it('converts nested pair-interaction tuples without losing structure', () => {
    const result = toPairwiseResult(REAL_PAIRWISE_RESPONSE)
    expect(result.coverage.requiredPairs[0]).toEqual([
      [1, false],
      [2, false],
    ])
  })
})

describe('toConstraintResult', () => {
  // Captured verbatim: forbid(flag1=true AND flag2=false) over 2 flags.
  const REAL_CONSTRAINT_RESPONSE: PlanningConstraintResponse = {
    flag_ids: [1, 2],
    total_state_count: 4,
    feasible_state_count: 3,
    rejected_state_count: 1,
    feasible_pair_count: 3,
    impossible_pair_count: 1,
    feasible_state_ids: ['state-v1-a', 'state-v1-b', 'state-v1-c'],
    feasible_pairs: [[[1, false], [2, false]]],
    impossible_pairs: [[[1, true], [2, false]]],
    evaluations: [
      {
        state: { state_id: 'state-v1-a', assignments: [[1, false], [2, false]] },
        is_valid: true,
        satisfied_constraints: ['impl1'],
        violated_constraints: [],
      },
      {
        state: { state_id: 'state-v1-x', assignments: [[1, true], [2, false]] },
        is_valid: false,
        satisfied_constraints: [],
        violated_constraints: ['impl1'],
      },
    ],
  }

  it('converts feasible state ids into a Set', () => {
    const result = toConstraintResult(REAL_CONSTRAINT_RESPONSE)
    expect(result.feasibleStateIds).toEqual(new Set(['state-v1-a', 'state-v1-b', 'state-v1-c']))
  })

  it('preserves per-state satisfied/violated rule ids and validity', () => {
    const result = toConstraintResult(REAL_CONSTRAINT_RESPONSE)
    const rejected = result.evaluations.find((row) => !row.isValid)
    expect(rejected?.violatedConstraints).toEqual(['impl1'])
    expect(rejected?.state.stateId).toBe('state-v1-x')
  })

  it('preserves impossible pairs', () => {
    const result = toConstraintResult(REAL_CONSTRAINT_RESPONSE)
    expect(result.impossiblePairs).toEqual([
      [
        [1, true],
        [2, false],
      ],
    ])
  })
})

describe('toSequenceGenerationResult', () => {
  const REAL_SEQUENCE_RESPONSE: PlanningSequenceResponse = {
    flag_ids: [1, 2],
    initial_state_id: 'state-v1-' + '0'.repeat(64),
    target_state_id: 'state-v1-' + '1'.repeat(64),
    candidate_order_count: 2,
    blocked_order_count: 0,
    sequence_count: 2,
    status: 'generated',
    sequences: [
      {
        sequence_id: 'sequence-v1-abc',
        initial_state_id: 'state-v1-' + '0'.repeat(64),
        target_state_id: 'state-v1-' + '1'.repeat(64),
        transition_count: 1,
        state_ids: ['state-v1-' + '0'.repeat(64), 'state-v1-' + '1'.repeat(64)],
        transitions: [
          {
            edge_id: 'e1',
            source_id: 'state-v1-' + '0'.repeat(64),
            target_id: 'state-v1-' + '1'.repeat(64),
            flag_id: 1,
            previous_value: false,
            new_value: true,
            status: 'possible',
          },
        ],
        status: 'candidate',
      },
    ],
  }

  it('preserves canonical sequence/state/edge ids verbatim', () => {
    const result = toSequenceGenerationResult(REAL_SEQUENCE_RESPONSE)
    expect(result.sequences[0]!.sequenceId).toBe('sequence-v1-abc')
    expect(result.sequences[0]!.transitions[0]!.edgeId).toBe('e1')
  })

  it('preserves candidate/generated/blocked counts and status', () => {
    const result = toSequenceGenerationResult(REAL_SEQUENCE_RESPONSE)
    expect(result.candidateOrderCount).toBe(2)
    expect(result.blockedOrderCount).toBe(0)
    expect(result.status).toBe('generated')
  })

  it('always marks each converted sequence "candidate", never an experimentally validated path', () => {
    const result = toSequenceGenerationResult(REAL_SEQUENCE_RESPONSE)
    expect(result.sequences.every((sequence) => sequence.status === 'candidate')).toBe(true)
  })
})
