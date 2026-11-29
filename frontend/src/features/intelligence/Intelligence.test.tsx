import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as api from '../../api/intelligence'
import * as experiments from '../../api/experiments'
import { RemoteConfigurationPanel } from '../experiments/RemoteConfigurationPanel'
import { FaultIntelligencePage } from './FaultIntelligencePage'
import { ResultSummary } from './ResultSummary'
import { parseExperiment } from '../../api/experiments'
import { record } from '../experiments/testFixture'
import { ReleasePlanningPage } from './ReleasePlanningPage'
vi.mock('../../api/experiments', async importOriginal => ({ ...await importOriginal<typeof experiments>(), getHistory: vi.fn().mockResolvedValue({ records: [], nextAfter: null }), getCapabilities: vi.fn().mockResolvedValue({ enabled: false, scenarioIds: [] }) }))
vi.mock('../../api/intelligence', async importOriginal => ({ ...await importOriginal<typeof api>(), intelligence: vi.fn(), releasePlan: vi.fn() }))
afterEach(() => { cleanup(); vi.clearAllMocks() })
const id = '11111111-1111-4111-8111-111111111111'
describe('Fault investigation authorization', () => {
  it('never executes on mount and requires source identity', async () => {
    await act(async () => { render(<FaultIntelligencePage />) })
    expect(api.intelligence).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Run controlled failure replay' })).toBeDisabled()
    await userEvent.click(screen.getByRole('tab', { name: 'Minimization' }))
    expect(screen.getByRole('button', { name: 'Run bounded minimization' })).toBeDisabled()
  })
  it('sends replay only on explicit initiation and shows uncertain outcome', async () => {
    vi.mocked(experiments.getCapabilities).mockResolvedValue({ enabled: true, scenarioIds: ['bank-schema-first'] })
    vi.mocked(api.intelligence).mockResolvedValue({ replay_id: id, source_experiment_id: id, replay_experiment_id: 'child', status: 'unresolved', baseline_match: false, recovery_verified: false })
    render(<FaultIntelligencePage />)
    await userEvent.type(screen.getByLabelText('Source experiment UUID'), id)
    expect(api.intelligence).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Run controlled failure replay' }))
    await waitFor(() => expect(api.intelligence).toHaveBeenCalledWith(`${id}/replay`, expect.any(Object), {}, expect.any(AbortSignal)))
    expect(await screen.findByText('unresolved')).toBeInTheDocument()
  })
  it('blocks out-of-range minimization budgets', async () => {
    render(<FaultIntelligencePage />)
    await userEvent.type(screen.getByLabelText('Source experiment UUID'), id)
    await userEvent.click(screen.getByRole('tab', { name: 'Minimization' }))
    const input = screen.getByLabelText('Maximum execution attempts (1–16)')
    await userEvent.clear(input); await userEvent.type(input, '17')
    expect(screen.getByRole('button', { name: 'Run bounded minimization' })).toBeDisabled()
  })
  it('validates scalar integer types', async () => {
    render(<RemoteConfigurationPanel />)
    const input = screen.getByLabelText('Candidate values (comma separated, 1–8)')
    await userEvent.clear(input); await userEvent.type(input, 'true')
    expect(screen.getByRole('button', { name: 'Run controlled scalar candidates' })).toBeDisabled()
  })
})
describe('Passive persisted investigation', () => {
  it('retrieves a replay report without submitting a replay', async () => {
    vi.mocked(api.intelligence).mockResolvedValue({ replay_id: id, source_experiment_id: id, replay_experiment_id: 'child', status: 'reproduced', baseline_match: true, configuration_match: true, workload_match: true, recovery_verified: true })
    render(<FaultIntelligencePage/>)
    await userEvent.click(screen.getByRole('tab', { name: 'Recorded reports' }))
    await userEvent.type(screen.getByLabelText('Recorded investigation report UUID'), id)
    await userEvent.click(screen.getByRole('button', { name: 'Open recorded investigation report' }))
    expect(api.intelligence).toHaveBeenCalledWith(`replays/${id}`, expect.any(Object), undefined, expect.any(AbortSignal))
    expect(await screen.findByText('reproduced')).toBeVisible()
    expect(screen.getByRole('region', { name: 'Failure investigation result' })).toHaveFocus()
  })
})
describe('Passive release planning', () => {
  it('does not discover or validate on mount', async () => {
    await act(async () => { render(<ReleasePlanningPage />) })
    expect(api.releasePlan).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Find shortest tested candidate' })).toBeDisabled()
  })
})
describe('Recorded evidence presentation', () => {
  it('picks original failure from persisted history and displays invariant checks', async () => {
    vi.mocked(experiments.getHistory).mockResolvedValueOnce({ records: [parseExperiment(record)], nextAfter: null })
    render(<FaultIntelligencePage />)
    await userEvent.click(await screen.findByRole('radio', { name: `Select bank-schema-first ${id}` }))
    expect(screen.getByLabelText('Source experiment UUID')).toHaveValue(id)
    expect(screen.getByText(/total: unevaluable/)).toBeInTheDocument()
  })
  it('derives release state selectors from selected recorded evidence', async () => {
    vi.mocked(experiments.getHistory).mockResolvedValueOnce({ records: [parseExperiment(record)], nextAfter: null })
    render(<ReleasePlanningPage />)
    await userEvent.click(await screen.findByRole('checkbox', { name: `Select bank-schema-first ${id}` }))
    expect(screen.getByLabelText('Initial recorded configuration')).toHaveValue(record.initial_state_id)
    expect(screen.getByLabelText('Target recorded configuration')).toHaveValue(record.final_state_id)
    expect(screen.getByRole('button', { name: 'Find shortest tested candidate' })).toBeEnabled()
    expect(api.releasePlan).not.toHaveBeenCalled()
  })
  it('shows recurring signature groups and conflicting evidence without opening JSON', () => {
    render(<ResultSummary result={{ groups: [{ fingerprint: 'signature', context_fingerprint: 'context', category: 'failure', experiment_ids: [id] }], without_failure_ids: [], untested_edge_ids: ['unknown-edge'], conflicting_edge_ids: ['conflict-edge'], failed_edge_ids: [], uncertain_edge_ids: [], missing_checkpoint_edge_ids: [] }}/>)
    expect(screen.getByText('signature')).toBeVisible()
    expect(screen.getByText('conflict-edge')).toBeVisible()
  })
})
describe('Bound result provenance and current scalar contracts', () => {
  it('keeps an in-flight fingerprint bound to submitted source after input changes', async () => {
    let complete!: (value: api.EvidenceDocument) => void
    vi.mocked(api.intelligence).mockReturnValueOnce(new Promise(resolve => { complete = resolve }))
    render(<FaultIntelligencePage />)
    const source = screen.getByLabelText('Source experiment UUID')
    await userEvent.type(source, id)
    await userEvent.click(screen.getByRole('button', { name: 'Inspect failure fingerprint' }))
    await userEvent.clear(source)
    await userEvent.type(source, '22222222-2222-4222-8222-222222222222')
    complete({ category: 'failure', fingerprint: 'bound-signature', tokens: [] })
    expect(await screen.findByTestId('submitted-context')).toHaveTextContent(`source: ${id};`)
    expect(screen.getByTestId('submitted-context')).not.toHaveTextContent('22222222-2222')
  })
  it('sends explicitly typed boolean candidates', async () => {
    vi.mocked(experiments.getCapabilities).mockResolvedValue({ enabled: true, scenarioIds: [] })
    vi.mocked(api.intelligence).mockResolvedValue({ report_id: id, cases: [], mode: 'controlled_typed_scalar', live_integration: 'unverified', limitations: [] })
    render(<RemoteConfigurationPanel />)
    await userEvent.selectOptions(screen.getByLabelText('Controlled feature'), 'lab_switch')
    await userEvent.click(screen.getByRole('button', { name: 'Run controlled scalar candidates' }))
    expect(api.intelligence).toHaveBeenCalledWith('remote-config', expect.any(Object), { feature: 'lab_switch', candidates: [{ kind: 'boolean', value: true }, { kind: 'boolean', value: false }] }, expect.any(AbortSignal))
  })
  it('distinguishes typed null from string in nullable policy candidates', async () => {
    vi.mocked(experiments.getCapabilities).mockResolvedValue({ enabled: true, scenarioIds: [] })
    vi.mocked(api.intelligence).mockResolvedValue({ report_id: id, cases: [], mode: 'controlled_typed_scalar', live_integration: 'unverified', limitations: [] })
    render(<RemoteConfigurationPanel />)
    await userEvent.selectOptions(screen.getByLabelText('Controlled feature'), 'nullable_policy')
    await userEvent.click(screen.getByRole('button', { name: 'Run controlled scalar candidates' }))
    expect(api.intelligence).toHaveBeenCalledWith('remote-config', expect.any(Object), { feature: 'nullable_policy', candidates: [{ kind: 'null', value: null }, { kind: 'string', value: 'relaxed' }] }, expect.any(AbortSignal))
  })
})
