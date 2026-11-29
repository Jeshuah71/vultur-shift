import { renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { NetworkError } from '../../../api/client'
import * as planningApi from '../../../api/planning'
import type { ConstraintSet } from '../../../types/stateSpace'
import { usePlanningPairwise } from './usePlanningPairwise'

vi.mock('../../../api/planning')

const NO_CONSTRAINTS: ConstraintSet = { rules: [] }

const SAMPLE_RESPONSE = {
  flag_ids: [1, 2, 3],
  selected_states: [{ state_id: 'state-v1-a', assignments: [[1, false], [2, false], [3, false]] as [number, boolean][] }],
  coverage: {
    exhaustive_state_count: 8,
    feasible_state_count: 8,
    selected_state_count: 4,
    total_required_pairs: 12,
    total_covered_pairs: 12,
    required_pairs: [] as never[],
    covered_pairs: [] as never[],
    uncovered_pairs: [] as never[],
    coverage_percentage: 100,
    reduction_percentage: 50,
    feasible_reduction_percentage: 50,
  },
  algorithm: 'deterministic_greedy_set_cover' as const,
  optimality: 'not_proven' as const,
}

describe('usePlanningPairwise', () => {
  it('reports success with the converted PairwiseResult', async () => {
    vi.mocked(planningApi.getPlanningPairwise).mockResolvedValue(SAMPLE_RESPONSE)

    const { result } = renderHook(() => usePlanningPairwise([1, 2, 3], NO_CONSTRAINTS))
    expect(result.current.status).toBe('loading')
    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(result.current).toMatchObject({
      status: 'success',
      data: { selectedStates: [{ stateId: 'state-v1-a' }], optimality: 'not_proven' },
    })
  })

  it('reports a readable error on backend unavailability', async () => {
    vi.mocked(planningApi.getPlanningPairwise).mockRejectedValue(new NetworkError(new Error('offline')))

    const { result } = renderHook(() => usePlanningPairwise([1], NO_CONSTRAINTS))
    await waitFor(() => expect(result.current.status).toBe('error'))
    expect(result.current).toMatchObject({ status: 'error' })
  })

  it('re-fetches when the constraint declaration changes', async () => {
    vi.mocked(planningApi.getPlanningPairwise).mockResolvedValue(SAMPLE_RESPONSE)

    const { rerender } = renderHook(
      ({ constraints }: { constraints: ConstraintSet }) => usePlanningPairwise([1, 2], constraints),
      { initialProps: { constraints: NO_CONSTRAINTS } },
    )
    await waitFor(() => expect(planningApi.getPlanningPairwise).toHaveBeenCalledTimes(1))

    rerender({
      constraints: { rules: [{ ruleId: 'r1', kind: 'forbid', conditions: [{ flagId: 1, value: true }] }] },
    })
    await waitFor(() => expect(planningApi.getPlanningPairwise).toHaveBeenCalledTimes(2))
  })
})
