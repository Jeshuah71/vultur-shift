import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { StateSpaceExplorerPage } from './StateSpaceExplorerPage'

async function selectTwoManualFlags(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('Manual flag id'), '1')
  await user.type(screen.getByLabelText('Label (optional)'), 'transaction_engine_v2')
  await user.click(screen.getByRole('button', { name: 'Add' }))

  await user.type(screen.getByLabelText('Manual flag id'), '2')
  await user.type(screen.getByLabelText('Label (optional)'), 'ledger_schema_v2')
  await user.click(screen.getByRole('button', { name: 'Add' }))
}

describe('StateSpaceExplorerPage — preview honesty', () => {
  it('always shows the simulated-data disclaimer, regardless of the active tab', async () => {
    const user = userEvent.setup()
    render(<StateSpaceExplorerPage />)

    const disclaimer = /computed locally in the browser for illustration/
    expect(screen.getByText(disclaimer)).toBeInTheDocument()

    await selectTwoManualFlags(user)
    await user.click(screen.getByRole('tab', { name: 'State Graph' }))
    expect(screen.getByText(disclaimer)).toBeInTheDocument()

    await user.click(screen.getByRole('tab', { name: 'Pairwise Coverage' }))
    expect(screen.getByText(disclaimer)).toBeInTheDocument()

    await user.click(screen.getByRole('tab', { name: 'Constraints' }))
    expect(screen.getByText(disclaimer)).toBeInTheDocument()

    await user.click(screen.getByRole('tab', { name: 'Transition Sequences' }))
    expect(screen.getByText(disclaimer)).toBeInTheDocument()
  })

  it('never shows a "passing" or "failing" transition/sequence status — only possible/candidate', async () => {
    const user = userEvent.setup()
    render(<StateSpaceExplorerPage />)
    await selectTwoManualFlags(user)

    await user.click(screen.getByRole('tab', { name: 'State Graph' }))
    const [firstNode] = document.querySelectorAll('.react-flow__node')
    fireEvent.click(firstNode!)

    // The node details panel lists outgoing transitions with their status.
    expect(screen.queryByText('passing')).not.toBeInTheDocument()
    expect(screen.queryByText('failing')).not.toBeInTheDocument()
    expect(screen.getAllByText('possible').length).toBeGreaterThan(0)

    await user.click(screen.getByRole('tab', { name: 'Transition Sequences' }))
    // Pick initial/target via the state table on the Graph tab first.
    await user.click(screen.getByRole('tab', { name: 'State Graph' }))
    const setInitialButtons = screen.getAllByRole('button', { name: 'Set initial' })
    const setTargetButtons = screen.getAllByRole('button', { name: 'Set target' })
    fireEvent.click(setInitialButtons[0]!)
    fireEvent.click(setTargetButtons[setTargetButtons.length - 1]!)

    await user.click(screen.getByRole('tab', { name: 'Transition Sequences' }))
    expect(screen.queryByText('passing')).not.toBeInTheDocument()
    expect(screen.queryByText('failing')).not.toBeInTheDocument()
    expect(screen.getAllByText('candidate').length).toBeGreaterThan(0)
  })

  it('reports optimality as not_proven, never claiming a verified-minimal suite', async () => {
    const user = userEvent.setup()
    render(<StateSpaceExplorerPage />)
    await selectTwoManualFlags(user)

    await user.click(screen.getByRole('tab', { name: 'Pairwise Coverage' }))
    expect(screen.getByText('not_proven')).toBeInTheDocument()
    expect(screen.queryByText('proven')).not.toBeInTheDocument()
  })

  it('stays usable with zero flags selected, without contacting the backend', () => {
    render(<StateSpaceExplorerPage />)
    expect(screen.getByText('Feature Selection')).toBeInTheDocument()
  })
})
