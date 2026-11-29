import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { NetworkError } from '../../../api/client'
import * as planningApi from '../../../api/planning'
import type { ConstraintSet } from '../../../types/stateSpace'
import { LiveConstraintSection } from './LiveConstraintSection'

vi.mock('../../../api/planning')

const NO_CONSTRAINTS: ConstraintSet = { rules: [] }

describe('LiveConstraintSection', () => {
  it('renders the backend-generated banner and feasible/rejected counts once loaded', async () => {
    vi.mocked(planningApi.getPlanningConstraints).mockResolvedValue({
      flag_ids: [1, 2],
      total_state_count: 4,
      feasible_state_count: 3,
      rejected_state_count: 1,
      feasible_pair_count: 3,
      impossible_pair_count: 1,
      feasible_state_ids: ['state-v1-a', 'state-v1-b', 'state-v1-c'],
      feasible_pairs: [],
      impossible_pairs: [],
      // Realistic shape: the backend always returns one evaluation per
      // state in the space, feasible or not (verified against a real
      // response) — never an empty array alongside a nonzero feasible count.
      evaluations: [
        {
          state: { state_id: 'state-v1-a', assignments: [[1, false], [2, false]] },
          is_valid: true,
          satisfied_constraints: ['impl1'],
          violated_constraints: [],
        },
        {
          state: { state_id: 'state-v1-b', assignments: [[1, false], [2, true]] },
          is_valid: true,
          satisfied_constraints: ['impl1'],
          violated_constraints: [],
        },
        {
          state: { state_id: 'state-v1-c', assignments: [[1, true], [2, true]] },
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
    })

    render(<LiveConstraintSection flagIds={[1, 2]} constraints={NO_CONSTRAINTS} />)
    expect(screen.getByText(/Requesting POST/)).toBeInTheDocument()

    await waitFor(() => expect(screen.getByText('3 feasible')).toBeInTheDocument())
    expect(screen.getByText('1 rejected')).toBeInTheDocument()
    expect(screen.getByText(/Backend-generated/)).toBeInTheDocument()
  })

  it('shows an error with retry on backend unavailability', async () => {
    vi.mocked(planningApi.getPlanningConstraints).mockRejectedValue(new NetworkError(new Error('offline')))

    render(<LiveConstraintSection flagIds={[1]} constraints={NO_CONSTRAINTS} />)
    expect(await screen.findByRole('alert')).toBeInTheDocument()
  })
})
