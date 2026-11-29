import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { CandidateSequence, SequenceGenerationResult } from '../../../types/stateSpace'
import type { FlagRef } from '../flagRef'
import { SequenceResultView } from './SequenceResultView'

const flags: FlagRef[] = [
  { id: 1, name: 'flag-1', source: 'manual' },
  { id: 2, name: 'flag-2', source: 'manual' },
]

function makeSequences(count: number): CandidateSequence[] {
  return Array.from({ length: count }, (_, i) => ({
    initialStateId: 'state-v1-initial',
    targetStateId: 'state-v1-target',
    stateIds: ['state-v1-initial', 'state-v1-target'],
    status: 'candidate' as const,
    sequenceId: `sequence-v1-${i}`,
    transitions: [
      {
        edgeId: `edge-${i}`,
        sourceId: 'state-v1-initial',
        targetId: 'state-v1-target',
        flagId: 1,
        previousValue: false,
        newValue: true,
        status: 'possible' as const,
      },
    ],
  }))
}

describe('SequenceResultView', () => {
  it('renders only a bounded first page, not all 720 sequences at once (6 differing flags, verified real-backend case)', () => {
    const result: SequenceGenerationResult = {
      sequences: makeSequences(720),
      candidateOrderCount: 720,
      blockedOrderCount: 0,
      status: 'generated',
    }
    render(<SequenceResultView result={result} flags={flags} />)

    // Only one page's worth of sequence blocks mounted, never all 720.
    const rendered = screen.getAllByText('candidate')
    expect(rendered.length).toBeLessThan(720)
    expect(rendered.length).toBeGreaterThan(0)
    expect(screen.getByText(/700 not shown/)).toBeInTheDocument()
  })

  it('reveals more sequences on "Show more" without ever mounting all of them in one click', async () => {
    const user = userEvent.setup()
    const result: SequenceGenerationResult = {
      sequences: makeSequences(720),
      candidateOrderCount: 720,
      blockedOrderCount: 0,
      status: 'generated',
    }
    render(<SequenceResultView result={result} flags={flags} />)

    const initialCount = screen.getAllByText('candidate').length
    await user.click(screen.getByRole('button', { name: /Show \d+ more/ }))

    const afterCount = screen.getAllByText('candidate').length
    expect(afterCount).toBeGreaterThan(initialCount)
    expect(afterCount).toBeLessThan(720)
  })

  it('shows no "Show more" button when every sequence already fits on one page', () => {
    const result: SequenceGenerationResult = {
      sequences: makeSequences(3),
      candidateOrderCount: 3,
      blockedOrderCount: 0,
      status: 'generated',
    }
    render(<SequenceResultView result={result} flags={flags} />)

    expect(screen.queryByRole('button', { name: /Show \d+ more/ })).not.toBeInTheDocument()
    expect(screen.getAllByText('candidate')).toHaveLength(3)
  })

  it('never labels a candidate sequence as an experimentally validated release path', () => {
    const result: SequenceGenerationResult = {
      sequences: makeSequences(2),
      candidateOrderCount: 2,
      blockedOrderCount: 0,
      status: 'generated',
    }
    render(<SequenceResultView result={result} flags={flags} />)

    expect(screen.queryByText(/validated/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/release path/i)).not.toBeInTheDocument()
    expect(screen.getAllByText('candidate').length).toBeGreaterThan(0)
  })
})
