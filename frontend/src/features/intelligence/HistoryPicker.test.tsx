import { useState } from 'react'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getHistory, parseExperiment, type Experiment } from '../../api/experiments'
import { record, uuid } from '../experiments/testFixture'
import { HistoryPicker } from './HistoryPicker'
vi.mock('../../api/experiments', async original => ({ ...await original<typeof import('../../api/experiments')>(), getHistory: vi.fn() }))
const child = '22222222-2222-4222-8222-222222222222'
function Harness() { const [selected, setSelected] = useState<Experiment[]>([]); return <HistoryPicker multiple selectedIds={selected.map(r => r.id)} onSelect={(r, checked) => setSelected(old => checked ? [...old, r] : old.filter(x => x.id !== r.id))}/> }
beforeEach(() => { vi.mocked(getHistory).mockResolvedValue({ records: [parseExperiment(record), { ...parseExperiment(record), id: child, purpose: 'minimization', execution: 'completed' }], nextAfter: child }) })
afterEach(() => { cleanup(); vi.clearAllMocks() })
describe('Shared recorded experiment selection', () => {
  it('filters only the loaded page and keeps hidden selections', async () => {
    const user = userEvent.setup(); render(<Harness/>)
    await user.click(await screen.findByRole('checkbox', { name: `Select bank-schema-first ${uuid}` }))
    await user.selectOptions(screen.getByLabelText('Purpose'), 'minimization')
    expect(screen.queryByRole('checkbox', { name: `Select bank-schema-first ${uuid}` })).not.toBeInTheDocument()
    expect(screen.getByText(/1 selected · 1 of 2 loaded/)).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Purpose'), '')
    expect(screen.getByRole('checkbox', { name: `Select bank-schema-first ${uuid}` })).toBeChecked()
    await user.type(screen.getByLabelText('Search current page by experiment ID'), child)
    expect(screen.getAllByRole('checkbox')).toHaveLength(1)
    expect(getHistory).toHaveBeenCalledTimes(1)
  })
  it('uses the backend cursor, preserves selection and aborts pending reads on unmount', async () => {
    const user = userEvent.setup(); const view = render(<Harness/>)
    await user.click(await screen.findByRole('checkbox', { name: `Select bank-schema-first ${uuid}` }))
    vi.mocked(getHistory).mockImplementationOnce(() => new Promise(() => {}))
    await user.click(screen.getByRole('button', { name: 'Next history page' }))
    await waitFor(() => expect(getHistory).toHaveBeenLastCalledWith(child, expect.any(AbortSignal)))
    expect(screen.getByText(/1 selected/)).toBeInTheDocument()
    const signal = vi.mocked(getHistory).mock.calls.at(-1)![1]!
    view.unmount(); expect(signal.aborted).toBe(true)
  })
})
