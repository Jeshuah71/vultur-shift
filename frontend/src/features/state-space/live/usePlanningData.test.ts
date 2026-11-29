import { renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ApiError, NetworkError } from '../../../api/client'
import * as planningApi from '../../../api/planning'
import type { ConstraintSet } from '../../../types/stateSpace'
import { usePlanningData } from './usePlanningData'

vi.mock('../../../api/planning')

const NO_CONSTRAINTS: ConstraintSet = { rules: [] }

const SAMPLE_STATES_RESPONSE = {
  flag_ids: [1, 2, 3],
  state_count: 8,
  states: [{ state_id: 'state-v1-abc', assignments: [[1, false], [2, false], [3, false]] as [number, boolean][] }],
}

const SAMPLE_GRAPH_RESPONSE = {
  flag_ids: [1, 2, 3],
  node_count: 8,
  edge_count: 24,
  nodes: [{ state_id: 'state-v1-abc', assignments: [[1, false], [2, false], [3, false]] as [number, boolean][] }],
  edges: [] as never[],
}

describe('usePlanningData', () => {
  it('reports success with both endpoints combined', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue(SAMPLE_STATES_RESPONSE)
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(SAMPLE_GRAPH_RESPONSE)

    const { result } = renderHook(() => usePlanningData([1, 2, 3], NO_CONSTRAINTS))

    expect(result.current.status).toBe('loading')
    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(result.current).toMatchObject({
      status: 'success',
      data: { stateCount: 8, nodeCount: 8, edgeCount: 24 },
    })
  })

  it('forwards the declared constraints to the graph request only (not /states)', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue(SAMPLE_STATES_RESPONSE)
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(SAMPLE_GRAPH_RESPONSE)

    const constraints: ConstraintSet = {
      rules: [{ ruleId: 'r1', kind: 'forbid', conditions: [{ flagId: 1, value: true }] }],
    }
    renderHook(() => usePlanningData([1, 2, 3], constraints))

    await waitFor(() =>
      expect(planningApi.getPlanningGraph).toHaveBeenCalledWith(
        expect.objectContaining({
          constraints: { rules: [{ rule_id: 'r1', kind: 'forbid', conditions: [{ flag_id: 1, value: true }] }] },
        }),
        expect.anything(),
      ),
    )
    // F05 state generation has no notion of constraints.
    expect(planningApi.getPlanningStates).toHaveBeenCalledWith(
      expect.not.objectContaining({ constraints: expect.anything() }),
      expect.anything(),
    )
  })

  it('reports a readable error when the backend is unreachable', async () => {
    vi.mocked(planningApi.getPlanningStates).mockRejectedValue(new NetworkError(new Error('offline')))
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(SAMPLE_GRAPH_RESPONSE)

    const { result } = renderHook(() => usePlanningData([1], NO_CONSTRAINTS))

    await waitFor(() => expect(result.current.status).toBe('error'))
    expect(result.current).toMatchObject({
      status: 'error',
      message: 'Could not reach the backend. Is it running on the configured origin?',
    })
  })

  it('reports a resource-limit rejection distinctly from a network failure', async () => {
    vi.mocked(planningApi.getPlanningStates).mockRejectedValue(new ApiError(422, 'invalid_planning_request'))
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(SAMPLE_GRAPH_RESPONSE)

    const { result } = renderHook(() =>
      usePlanningData(Array.from({ length: 10 }, (_, i) => i + 1), NO_CONSTRAINTS),
    )

    await waitFor(() => expect(result.current.status).toBe('error'))
    expect(result.current).toMatchObject({
      status: 'error',
      message: 'Backend reported "invalid_planning_request" (HTTP 422).',
    })
  })

  it('never silently falls back to any default data after an error', async () => {
    vi.mocked(planningApi.getPlanningStates).mockRejectedValue(new NetworkError(new Error('offline')))
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(SAMPLE_GRAPH_RESPONSE)

    const { result } = renderHook(() => usePlanningData([1], NO_CONSTRAINTS))
    await waitFor(() => expect(result.current.status).toBe('error'))

    expect(result.current).not.toHaveProperty('data')
  })

  it('applies only the latest selection’s result when requests resolve out of order (stale-request guard)', async () => {
    let resolveFirst!: () => void
    let resolveSecond!: () => void

    vi.mocked(planningApi.getPlanningStates).mockImplementation((body) =>
      body.flag_ids.length === 1
        ? new Promise((resolve) => {
            resolveFirst = () => resolve(SAMPLE_STATES_RESPONSE)
          })
        : new Promise((resolve) => {
            resolveSecond = () => resolve({ ...SAMPLE_STATES_RESPONSE, state_count: 4 })
          }),
    )
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(SAMPLE_GRAPH_RESPONSE)

    const { result, rerender } = renderHook(
      ({ flagIds }: { flagIds: number[] }) => usePlanningData(flagIds, NO_CONSTRAINTS),
      { initialProps: { flagIds: [1] } },
    )

    rerender({ flagIds: [1, 2] })

    // Resolve the stale (first) request after the fresh (second) one, the
    // worst case for a naive implementation that doesn't guard staleness.
    resolveSecond()
    await waitFor(() => expect(result.current.status).toBe('success'))
    resolveFirst()

    // Give any stray stale update a chance to land before asserting.
    await new Promise((resolve) => setTimeout(resolve, 10))

    expect(result.current).toMatchObject({ status: 'success', data: { stateCount: 4 } })
  })

  it('invalidates the previous result when only the constraint declaration changes (same flags)', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue(SAMPLE_STATES_RESPONSE)
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(SAMPLE_GRAPH_RESPONSE)

    const { result, rerender } = renderHook(
      ({ constraints }: { constraints: ConstraintSet }) => usePlanningData([1, 2], constraints),
      { initialProps: { constraints: NO_CONSTRAINTS } },
    )
    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(planningApi.getPlanningGraph).toHaveBeenCalledTimes(1)

    const newConstraints: ConstraintSet = {
      rules: [{ ruleId: 'r1', kind: 'forbid', conditions: [{ flagId: 1, value: true }] }],
    }
    rerender({ constraints: newConstraints })

    expect(result.current.status).toBe('loading')
    await waitFor(() => expect(planningApi.getPlanningGraph).toHaveBeenCalledTimes(2))
  })
})
