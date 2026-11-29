import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { NetworkError } from '../../../api/client'
import * as planningApi from '../../../api/planning'
import type { ConstraintSet } from '../../../types/stateSpace'
import type { FlagRef } from '../flagRef'
import { LivePairwiseSection } from './LivePairwiseSection'

vi.mock('../../../api/planning')

const flags: FlagRef[] = [{ id: 1, name: 'flag-1', source: 'manual' }]
const NO_CONSTRAINTS: ConstraintSet = { rules: [] }

describe('LivePairwiseSection', () => {
  it('renders the backend-generated banner and coverage once loaded', async () => {
    vi.mocked(planningApi.getPlanningPairwise).mockResolvedValue({
      flag_ids: [1],
      selected_states: [],
      coverage: {
        exhaustive_state_count: 2,
        feasible_state_count: 2,
        selected_state_count: 2,
        total_required_pairs: 0,
        total_covered_pairs: 0,
        required_pairs: [],
        covered_pairs: [],
        uncovered_pairs: [],
        coverage_percentage: null,
        reduction_percentage: 0,
        feasible_reduction_percentage: 0,
      },
      algorithm: 'deterministic_greedy_set_cover',
      optimality: 'not_proven',
    })

    render(<LivePairwiseSection flagIds={[1]} flags={flags} constraints={NO_CONSTRAINTS} />)
    expect(screen.getByText(/Requesting POST/)).toBeInTheDocument()

    await waitFor(() => expect(screen.getByText('not_proven')).toBeInTheDocument())
    expect(screen.getByText(/Backend-generated/)).toBeInTheDocument()
  })

  it('shows an error with retry on backend unavailability', async () => {
    vi.mocked(planningApi.getPlanningPairwise).mockRejectedValue(new NetworkError(new Error('offline')))

    render(<LivePairwiseSection flagIds={[1]} flags={flags} constraints={NO_CONSTRAINTS} />)
    expect(await screen.findByRole('alert')).toBeInTheDocument()
  })
})
