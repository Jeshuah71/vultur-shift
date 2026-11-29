import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import * as planningApi from '../../../api/planning'
import type { ConstraintSet } from '../../../types/stateSpace'
import type { FlagRef } from '../flagRef'
import { LiveSequenceSection } from './LiveSequenceSection'

vi.mock('../../../api/planning')

const flags: FlagRef[] = [{ id: 1, name: 'flag-1', source: 'manual' }]
const NO_CONSTRAINTS: ConstraintSet = { rules: [] }
const INITIAL = 'state-v1-' + '0'.repeat(64)
const TARGET = 'state-v1-' + '1'.repeat(64)

describe('LiveSequenceSection', () => {
  it('prompts for a selection and never calls the endpoint when ids are missing', () => {
    render(
      <LiveSequenceSection
        flagIds={[1]}
        flags={flags}
        constraints={NO_CONSTRAINTS}
        initialStateId={null}
        targetStateId={null}
      />,
    )
    expect(screen.getByText(/Pick an initial and a target state/)).toBeInTheDocument()
    expect(planningApi.getPlanningSequences).not.toHaveBeenCalled()
  })

  it('prompts instead of calling the endpoint when a leftover preview-mode id is not canonical', () => {
    render(
      <LiveSequenceSection
        flagIds={[1]}
        flags={flags}
        constraints={NO_CONSTRAINTS}
        initialStateId="preview-state-1:0"
        targetStateId="preview-state-1:1"
      />,
    )
    expect(screen.getByText(/Pick an initial and a target state/)).toBeInTheDocument()
    expect(planningApi.getPlanningSequences).not.toHaveBeenCalled()
  })

  it('calls the endpoint once both ids are canonical backend ids, and renders the result', async () => {
    vi.mocked(planningApi.getPlanningSequences).mockResolvedValue({
      flag_ids: [1],
      initial_state_id: INITIAL,
      target_state_id: TARGET,
      candidate_order_count: 1,
      blocked_order_count: 0,
      sequence_count: 1,
      status: 'generated',
      sequences: [],
    })

    render(
      <LiveSequenceSection
        flagIds={[1]}
        flags={flags}
        constraints={NO_CONSTRAINTS}
        initialStateId={INITIAL}
        targetStateId={TARGET}
      />,
    )

    await waitFor(() =>
      expect(planningApi.getPlanningSequences).toHaveBeenCalledWith(
        expect.objectContaining({ initial_state_id: INITIAL, target_state_id: TARGET }),
        expect.anything(),
      ),
    )
    expect(await screen.findByText(/Backend-generated/)).toBeInTheDocument()
  })
})
