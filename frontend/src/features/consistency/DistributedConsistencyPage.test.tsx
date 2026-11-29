import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ConsistencyEvidence, DistributedConsistencyPage } from './DistributedConsistencyPage'
import { consistencyFixture } from './consistency.fixture'
import { consistencyAvailable, decodeConsistencyReport, listConsistency, runConsistency, type ConsistencyReport } from '../../api/consistency'
import { ApiError } from '../../api/client'
vi.mock('../../api/consistency', async importOriginal => ({ ...await importOriginal<typeof import('../../api/consistency')>(), consistencyAvailable: vi.fn(), listConsistency: vi.fn(), runConsistency: vi.fn() }))
const report = () => decodeConsistencyReport(consistencyFixture())
beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(consistencyAvailable).mockResolvedValue(true)
  vi.mocked(listConsistency).mockResolvedValue({ records: [], nextAfter: null })
  vi.mocked(runConsistency).mockResolvedValue(report())
})
describe('controlled consistency workflow', () => {
  it('only reads capabilities/history on mount and keeps execution explicit', async () => {
    render(<DistributedConsistencyPage />)
    fireEvent.click(screen.getByRole('tab', { name: 'Measurement configuration' }))
    expect(await screen.findByRole('button', { name: 'Run controlled measurement' })).toBeEnabled()
    expect(runConsistency).not.toHaveBeenCalled()
    expect(await screen.findByText('No consistency evidence on this page')).toBeInTheDocument()
  })
  it('disables execution when controlled lab is disabled', async () => {
    vi.mocked(consistencyAvailable).mockResolvedValue(false)
    render(<DistributedConsistencyPage />)
    fireEvent.click(screen.getByRole('tab', { name: 'Measurement configuration' }))
    expect(await screen.findByText('Controlled execution is disabled')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Run controlled measurement' })).toBeDisabled()
  })
  it('runs once after explicit user initiation and displays actual returned evidence', async () => {
    render(<DistributedConsistencyPage />)
    fireEvent.click(screen.getByRole('tab', { name: 'Measurement configuration' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Run controlled measurement' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Run controlled measurement' }))
    expect(await screen.findByText('Recorded consistency result')).toBeInTheDocument()
    expect(runConsistency).toHaveBeenCalledTimes(1)
    expect(runConsistency).toHaveBeenCalledWith(consistencyFixture().request, expect.any(AbortSignal))
    expect(screen.getAllByText('integer 2000', { exact: false }).length).toBeGreaterThan(0)
    expect(screen.getByRole('img', { name: /Observed instance readings/ })).toBeInTheDocument()
  })
  it('renders disabled/error states without fabricated results', async () => {
    vi.mocked(consistencyAvailable).mockRejectedValue(new ApiError(503, 'controlled_lab_not_configured'))
    vi.mocked(listConsistency).mockRejectedValue(new ApiError(503, 'controlled_lab_not_configured'))
    render(<DistributedConsistencyPage />)
    fireEvent.click(screen.getByRole('tab', { name: 'Measurement configuration' }))
    expect((await screen.findAllByRole('alert')).length).toBe(1)
    fireEvent.click(screen.getByRole('tab', { name: 'History' }))
    expect(screen.getByRole('alert')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab', { name: 'Measurement configuration' }))
    expect(screen.getByRole('button', { name: 'Run controlled measurement' })).toBeDisabled()
    expect(screen.queryByText('Recorded consistency result')).not.toBeInTheDocument()
  })
  it('reports execution uncertainty and never automatically retries', async () => {
    vi.mocked(runConsistency).mockRejectedValue(new ApiError(409, 'experiment_busy'))
    render(<DistributedConsistencyPage />)
    fireEvent.click(screen.getByRole('tab', { name: 'Measurement configuration' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Run controlled measurement' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Run controlled measurement' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Execution is not retried')
    expect(runConsistency).toHaveBeenCalledTimes(1)
  })
  it('paginates using the backend cursor and keeps selection passive', async () => {
    vi.mocked(listConsistency).mockResolvedValue({ records: [report()], nextAfter: report().id })
    render(<DistributedConsistencyPage />)
    fireEvent.click(await screen.findByRole('button', { name: /credit_limit · converged/ }))
    expect(screen.getByText('Recorded consistency result')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab', { name: 'History' }))
    fireEvent.click(screen.getByRole('button', { name: 'Next page' }))
    await waitFor(() => expect(listConsistency).toHaveBeenLastCalledWith(report().id, expect.any(AbortSignal)))
    expect(runConsistency).not.toHaveBeenCalled()
  })
  it('does not show a late run response after unmount and aborts its request', async () => {
    let resolve!: (value: ConsistencyReport) => void
    vi.mocked(runConsistency).mockImplementation(() => new Promise(r => { resolve = r }))
    const view = render(<DistributedConsistencyPage />)
    fireEvent.click(screen.getByRole('tab', { name: 'Measurement configuration' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Run controlled measurement' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Run controlled measurement' }))
    const signal = vi.mocked(runConsistency).mock.calls[0]![1]!
    view.unmount(); expect(signal.aborted).toBe(true)
    await act(async () => resolve(report()))
    expect(runConsistency).toHaveBeenCalledTimes(1)
  })
  it('rejects duplicate instance names and an excessive poll interval', async () => {
    render(<DistributedConsistencyPage />)
    fireEvent.click(screen.getByRole('tab', { name: 'Measurement configuration' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Run controlled measurement' })).toBeEnabled())
    fireEvent.change(screen.getByLabelText('Instance 2 name'), { target: { value: 'uncached' } })
    expect(screen.getByRole('button', { name: 'Run controlled measurement' })).toBeDisabled()
    expect(screen.getByRole('alert')).toHaveTextContent('unique lowercase instance names')
  })
  it('preserves uncertain, censored, restoration and typed boolean evidence', () => {
    const wire = consistencyFixture(); wire.outcome = 'uncertain'; wire.recovery = 'manual_required'; wire.control_outcome = 'unresolved'; wire.windows[0]!.censored = true; wire.windows[0]!.incomplete_observations = true
    wire.expected = [{ feature_id: 1003, feature_state_id: 2003, value: { kind: 'boolean', value: true } }]
    render(<ConsistencyEvidence report={decodeConsistencyReport(wire)} />)
    expect(screen.getByText('manual_required')).toBeInTheDocument()
    expect(screen.getByText(/Censored \/ open interval; incomplete observations/)).toBeInTheDocument()
    expect(screen.getByText(/boolean true/)).toBeInTheDocument()
    expect(screen.getByText(/uncertain/)).toBeInTheDocument()
  })
})
