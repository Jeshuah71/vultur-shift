import { useState } from 'react'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Help, Identifier, ResultRegion, WorkspaceTabs } from './Workspace'
afterEach(cleanup)
function Harness() {
  const [value, setValue] = useState('first')
  return <WorkspaceTabs label="Evidence workflows" value={value} onChange={setValue} tabs={[{ id: 'first', label: 'First', content: <input aria-label="Preserved input"/> }, { id: 'second', label: 'Second', content: <p>Second evidence</p> }]}/>
}
describe('Evidence workspace controls', () => {
  it('supports arrow/Home/End navigation and preserves panel input', async () => {
    const user = userEvent.setup()
    render(<Harness/>)
    await user.type(screen.getByLabelText('Preserved input'), 'selected state')
    await user.click(screen.getByRole('tab', { name: 'First' }))
    await user.keyboard('{ArrowRight}')
    expect(screen.getByRole('tab', { name: 'Second' })).toHaveFocus()
    expect(screen.getByRole('tabpanel')).toHaveTextContent('Second evidence')
    await user.keyboard('{Home}')
    expect(screen.getByLabelText('Preserved input')).toHaveValue('selected state')
    expect(screen.getByRole('tab', { name: 'First' })).toHaveAttribute('aria-selected', 'true')
  })
  it('exposes explanatory text on explicit keyboard activation', async () => {
    const user = userEvent.setup()
    render(<Help label="Confirmed coverage">Confirmed changes are not passing checkpoints.</Help>)
    await user.tab(); await user.keyboard('{Enter}')
    expect(screen.getByText('Confirmed changes are not passing checkpoints.')).toBeVisible()
  })
  it('reveals and copies the full identifier, with a manual fallback', async () => {
    const user = userEvent.setup()
    const writeText = vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValue(new Error('denied'))
    const value = '11111111-1111-4111-8111-111111111111'
    render(<Identifier value={value} label="experiment ID"/>)
    await user.click(screen.getByText('11111111…11111111'))
    expect(screen.getByText(value)).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'Copy experiment ID' }))
    expect(writeText).toHaveBeenCalledWith(value)
    expect(await screen.findByRole('status')).toHaveTextContent('copy manually')
  })
  it('moves focus to a newly received result without inventing a response', () => {
    const view = render(<ResultRegion identity={null} label="Recorded results">No selection</ResultRegion>)
    view.rerender(<ResultRegion identity="actual-id" label="Recorded results">Observed result</ResultRegion>)
    expect(screen.getByRole('region', { name: 'Recorded results' })).toHaveFocus()
  })
})
