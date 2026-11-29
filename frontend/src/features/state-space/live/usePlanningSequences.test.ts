import { renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../../api/client'
import * as planningApi from '../../../api/planning'
import type { ConstraintSet } from '../../../types/stateSpace'
import { usePlanningSequences } from './usePlanningSequences'

vi.mock('../../../api/planning')

const NO_CONSTRAINTS: ConstraintSet = { rules: [] }
const INITIAL = 'state-v1-' + '0'.repeat(64)
const TARGET = 'state-v1-' + '1'.repeat(64)

const SAMPLE_RESPONSE = {
  flag_ids: [1, 2],
  initial_state_id: INITIAL,
  target_state_id: TARGET,
  candidate_order_count: 2,
  blocked_order_count: 0,
  sequence_count: 2,
  status: 'generated' as const,
  sequences: [] as never[],
}

describe('usePlanningSequences', () => {
  it('reports success with the converted SequenceGenerationResult', async () => {
    vi.mocked(planningApi.getPlanningSequences).mockResolvedValue(SAMPLE_RESPONSE)

    const { result } = renderHook(() => usePlanningSequences([1, 2], NO_CONSTRAINTS, INITIAL, TARGET))
    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(result.current).toMatchObject({
      status: 'success',
      data: { candidateOrderCount: 2, status: 'generated' },
    })
  })

  it('reports the real budget-rejection code distinctly (7! > MAX_CANDIDATE_ORDERS)', async () => {
    vi.mocked(planningApi.getPlanningSequences).mockRejectedValue(new ApiError(422, 'invalid_planning_request'))

    const { result } = renderHook(() =>
      usePlanningSequences([1, 2, 3, 4, 5, 6, 7], NO_CONSTRAINTS, INITIAL, TARGET),
    )
    await waitFor(() => expect(result.current.status).toBe('error'))
    expect(result.current).toMatchObject({
      message: 'Backend reported "invalid_planning_request" (HTTP 422).',
    })
  })

  it('re-fetches when the target state id changes', async () => {
    vi.mocked(planningApi.getPlanningSequences).mockResolvedValue(SAMPLE_RESPONSE)

    const { rerender } = renderHook(
      ({ target }: { target: string }) => usePlanningSequences([1, 2], NO_CONSTRAINTS, INITIAL, target),
      { initialProps: { target: TARGET } },
    )
    await waitFor(() => expect(planningApi.getPlanningSequences).toHaveBeenCalledTimes(1))

    rerender({ target: 'state-v1-' + '2'.repeat(64) })
    await waitFor(() => expect(planningApi.getPlanningSequences).toHaveBeenCalledTimes(2))
  })
})
