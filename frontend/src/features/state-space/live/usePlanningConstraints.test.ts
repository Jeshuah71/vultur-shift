import { renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { NetworkError } from '../../../api/client'
import * as planningApi from '../../../api/planning'
import type { ConstraintSet } from '../../../types/stateSpace'
import { usePlanningConstraints } from './usePlanningConstraints'

vi.mock('../../../api/planning')

const NO_CONSTRAINTS: ConstraintSet = { rules: [] }

const SAMPLE_RESPONSE = {
  flag_ids: [1, 2],
  total_state_count: 4,
  feasible_state_count: 3,
  rejected_state_count: 1,
  feasible_pair_count: 3,
  impossible_pair_count: 1,
  feasible_state_ids: ['state-v1-a', 'state-v1-b', 'state-v1-c'],
  feasible_pairs: [] as never[],
  impossible_pairs: [] as never[],
  evaluations: [] as never[],
}

describe('usePlanningConstraints', () => {
  it('reports success with the converted ConstraintResult', async () => {
    vi.mocked(planningApi.getPlanningConstraints).mockResolvedValue(SAMPLE_RESPONSE)

    const { result } = renderHook(() => usePlanningConstraints([1, 2], NO_CONSTRAINTS))
    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(result.current).toMatchObject({
      status: 'success',
      data: { feasibleStateIds: new Set(['state-v1-a', 'state-v1-b', 'state-v1-c']) },
    })
  })

  it('reports a readable error on backend unavailability', async () => {
    vi.mocked(planningApi.getPlanningConstraints).mockRejectedValue(new NetworkError(new Error('offline')))

    const { result } = renderHook(() => usePlanningConstraints([1], NO_CONSTRAINTS))
    await waitFor(() => expect(result.current.status).toBe('error'))
  })

  it('re-fetches when the flag selection changes', async () => {
    vi.mocked(planningApi.getPlanningConstraints).mockResolvedValue(SAMPLE_RESPONSE)

    const { rerender } = renderHook(
      ({ flagIds }: { flagIds: number[] }) => usePlanningConstraints(flagIds, NO_CONSTRAINTS),
      { initialProps: { flagIds: [1] } },
    )
    await waitFor(() => expect(planningApi.getPlanningConstraints).toHaveBeenCalledTimes(1))

    rerender({ flagIds: [1, 2] })
    await waitFor(() => expect(planningApi.getPlanningConstraints).toHaveBeenCalledTimes(2))
  })
})
