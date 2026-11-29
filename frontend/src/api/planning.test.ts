import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, MalformedResponseError, NetworkError } from './client'
import {
  getPlanningConstraints,
  getPlanningGraph,
  getPlanningPairwise,
  getPlanningSequences,
  getPlanningStates,
} from './planning'

describe('getPlanningStates', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('sends the exact documented request body and returns the real response shape', async () => {
    // Matches this milestone's own specified example request/response:
    // {"flag_ids":[1,2,3],"max_cases":1024} -> state_count 8.
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          flag_ids: [1, 2, 3],
          state_count: 8,
          states: [{ state_id: 'state-v1-abc', assignments: [[1, false], [2, false], [3, false]] }],
        }),
        { status: 200 },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    const result = await getPlanningStates({ flag_ids: [1, 2, 3], max_cases: 1024 })

    expect(result.state_count).toBe(8)
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/planning/states',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ flag_ids: [1, 2, 3], max_cases: 1024 }),
      }),
    )
  })

  it('throws MalformedResponseError when a required field is missing', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ flag_ids: [1, 2, 3] /* state_count/states missing */ }), {
        status: 200,
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(getPlanningStates({ flag_ids: [1, 2, 3] })).rejects.toBeInstanceOf(
      MalformedResponseError,
    )
  })

  it('propagates resource-limit rejection as ApiError with the real backend code', async () => {
    // backend/app/planning_router.py raises HTTPException(422, "invalid_planning_request")
    // when the domain layer (e.g. BooleanStateSpace) rejects an over-budget request.
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'invalid_planning_request' }), { status: 422 }),
    )
    vi.stubGlobal('fetch', fetchMock)

    const error = await getPlanningStates({ flag_ids: [1], max_cases: 2000 }).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).code).toBe('invalid_planning_request')
  })

  it('propagates backend unavailability as NetworkError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(getPlanningStates({ flag_ids: [1] })).rejects.toBeInstanceOf(NetworkError)
  })
})

describe('getPlanningGraph', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('sends the exact documented request body and returns the real response shape', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          flag_ids: [1, 2, 3],
          node_count: 8,
          edge_count: 24,
          nodes: [{ state_id: 'state-v1-abc', assignments: [[1, false], [2, false], [3, false]] }],
          edges: [
            {
              edge_id: 'state-v1-abc->state-v1-def',
              source_id: 'state-v1-abc',
              target_id: 'state-v1-def',
              flag_id: 1,
              previous_value: false,
              new_value: true,
              status: 'possible',
            },
          ],
        }),
        { status: 200 },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    const result = await getPlanningGraph({
      flag_ids: [1, 2, 3],
      max_cases: 1024,
      max_nodes: 1024,
      max_edges: 10240,
    })

    expect(result.node_count).toBe(8)
    expect(result.edge_count).toBe(24)
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/planning/graph',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ flag_ids: [1, 2, 3], max_cases: 1024, max_nodes: 1024, max_edges: 10240 }),
      }),
    )
  })

  it('throws MalformedResponseError when edges have the wrong shape', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          flag_ids: [1],
          node_count: 1,
          edge_count: 1,
          nodes: [],
          edges: [{ edge_id: 'x', source_id: 'a' /* missing target_id, flag_id, etc. */ }],
        }),
        { status: 200 },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(getPlanningGraph({ flag_ids: [1] })).rejects.toBeInstanceOf(MalformedResponseError)
  })

  it('forwards an AbortSignal to fetch for request cancellation', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    const controller = new AbortController()

    await getPlanningGraph({ flag_ids: [1] }, controller.signal).catch(() => {
      // The response body above is intentionally empty/malformed; only the
      // forwarded signal matters for this assertion.
    })

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/planning/graph',
      expect.objectContaining({ signal: controller.signal }),
    )
  })
})

describe('getPlanningPairwise', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('parses a real captured response (3 unconstrained flags -> 4 selected, 12/12 coverage)', async () => {
    // Captured verbatim: curl -X POST .../api/planning/pairwise -d '{"flag_ids":[1,2,3]}'
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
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
        }),
        { status: 200 },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    const result = await getPlanningPairwise({ flag_ids: [1, 2, 3] })

    expect(result.selected_states).toHaveLength(4)
    expect(result.coverage.total_required_pairs).toBe(12)
    expect(result.coverage.total_covered_pairs).toBe(12)
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/planning/pairwise',
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ flag_ids: [1, 2, 3] }) }),
    )
  })

  it('preserves a null coverage_percentage (N/A) rather than coercing it', async () => {
    // Captured verbatim from a contradictory-constraints request.
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          flag_ids: [1, 2],
          selected_states: [],
          coverage: {
            exhaustive_state_count: 4,
            feasible_state_count: 0,
            selected_state_count: 0,
            total_required_pairs: 0,
            total_covered_pairs: 0,
            required_pairs: [],
            covered_pairs: [],
            uncovered_pairs: [],
            coverage_percentage: null,
            reduction_percentage: 100.0,
            feasible_reduction_percentage: null,
          },
          algorithm: 'deterministic_greedy_set_cover',
          optimality: 'not_proven',
        }),
        { status: 200 },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    const result = await getPlanningPairwise({ flag_ids: [1, 2] })
    expect(result.coverage.coverage_percentage).toBeNull()
    expect(result.coverage.feasible_reduction_percentage).toBeNull()
  })

  it('throws MalformedResponseError when coverage is missing', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ flag_ids: [1], selected_states: [] }), { status: 200 }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(getPlanningPairwise({ flag_ids: [1] })).rejects.toBeInstanceOf(MalformedResponseError)
  })
})

describe('getPlanningConstraints', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('parses a real captured response (implication constraint -> 3 feasible, 1 rejected)', async () => {
    // Captured verbatim: forbid(flag1=true AND flag2=false) over 2 flags.
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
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
              state: { state_id: 'state-v1-x', assignments: [[1, true], [2, false]] },
              is_valid: false,
              satisfied_constraints: [],
              violated_constraints: ['impl1'],
            },
          ],
        }),
        { status: 200 },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    const result = await getPlanningConstraints({
      flag_ids: [1, 2],
      constraints: {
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
      },
    })

    expect(result.feasible_state_count).toBe(3)
    expect(result.rejected_state_count).toBe(1)
    expect(result.evaluations[0]!.violated_constraints).toEqual(['impl1'])
  })

  it('throws MalformedResponseError when evaluations are missing', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ flag_ids: [1], feasible_state_ids: [] }), { status: 200 }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(getPlanningConstraints({ flag_ids: [1] })).rejects.toBeInstanceOf(MalformedResponseError)
  })
})

describe('getPlanningSequences', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('parses a real captured response (2 differing flags -> 2 candidate orders)', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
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
              transition_count: 2,
              state_ids: ['state-v1-' + '0'.repeat(64), 'state-v1-mid', 'state-v1-' + '1'.repeat(64)],
              transitions: [
                {
                  edge_id: 'x->y',
                  source_id: 'state-v1-' + '0'.repeat(64),
                  target_id: 'state-v1-mid',
                  flag_id: 1,
                  previous_value: false,
                  new_value: true,
                  status: 'possible',
                },
              ],
              status: 'candidate',
            },
          ],
        }),
        { status: 200 },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    const result = await getPlanningSequences({
      flag_ids: [1, 2],
      initial_state_id: 'state-v1-' + '0'.repeat(64),
      target_state_id: 'state-v1-' + '1'.repeat(64),
    })

    expect(result.candidate_order_count).toBe(2)
    expect(result.sequences).toHaveLength(1)
    expect(result.sequences[0]!.status).toBe('candidate')
  })

  it('throws MalformedResponseError when a sequence entry is missing required fields', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          flag_ids: [1],
          initial_state_id: 'state-v1-' + '0'.repeat(64),
          target_state_id: 'state-v1-' + '1'.repeat(64),
          candidate_order_count: 1,
          blocked_order_count: 0,
          sequence_count: 1,
          status: 'generated',
          sequences: [{ sequence_id: 'sequence-v1-abc' /* missing everything else */ }],
        }),
        { status: 200 },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(
      getPlanningSequences({
        flag_ids: [1],
        initial_state_id: 'state-v1-' + '0'.repeat(64),
        target_state_id: 'state-v1-' + '1'.repeat(64),
      }),
    ).rejects.toBeInstanceOf(MalformedResponseError)
  })

  it('propagates a budget rejection (7 differing flags: 7! > MAX_CANDIDATE_ORDERS) as ApiError', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'invalid_planning_request' }), { status: 422 }),
    )
    vi.stubGlobal('fetch', fetchMock)

    const error = await getPlanningSequences({
      flag_ids: [1, 2, 3, 4, 5, 6, 7],
      initial_state_id: 'state-v1-' + '0'.repeat(64),
      target_state_id: 'state-v1-' + '1'.repeat(64),
    }).catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).code).toBe('invalid_planning_request')
  })
})
