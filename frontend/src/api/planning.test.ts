import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, MalformedResponseError, NetworkError } from './client'
import { getPlanningGraph, getPlanningStates } from './planning'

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
