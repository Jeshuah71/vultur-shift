import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup } from '@testing-library/react'
import { ExperimentLabPage } from './ExperimentLabPage'
import { TransitionIntelligencePage } from './TransitionIntelligencePage'
import { CoverageResults } from './CoverageWorkspace'
import { ExperimentDetails, EvidenceGraph } from './RecordedEvidence'
import { parseExperiment } from '../../api/experiments'
import { record, uuid } from './testFixture'
import userEvent from '@testing-library/user-event'
vi.mock('@xyflow/react', () => ({ ReactFlow: ({ edges }: { edges: { id: string; label: string }[] }) => <div>Recorded graph{edges.map(edge => <span key={edge.id}>{edge.label}</span>)}</div>, Controls: () => null, Background: () => null, MarkerType: { ArrowClosed: 'arrow' } }))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
describe('Experiment Lab', () => {
 it('does not execute on mount and disables unavailable execution', async () => { const fetcher = vi.fn((url: string) => Promise.resolve(new Response(JSON.stringify(url.includes('capabilities') ? { mode: 'controlled', live_integration: 'unverified', live_writes: false, enabled: false, scenario_ids: ['bank-schema-first'] } : { records: [], next_after: null }), { status: 200 }))); vi.stubGlobal('fetch', fetcher); render(<ExperimentLabPage />); expect(await screen.findByRole('button', { name: 'Run controlled scenario' })).toBeDisabled(); expect(await screen.findByText('No recorded experiments on this page')).toBeInTheDocument(); expect(fetcher.mock.calls.every(call => call.length === 1 || !JSON.stringify(call).includes('POST'))).toBe(true) })
 it('renders actual chronology, uncertain invariant checks and separate recovery', () => { render(<ExperimentDetails experiment={parseExperiment(record)} />); expect(screen.getByText('run_started')).toBeInTheDocument(); expect(screen.getByText('Unknown')).toBeInTheDocument(); expect(screen.getByText('unevaluable / missing_observation')).toBeInTheDocument(); expect(screen.getByText('verified (separate from flag restoration)')).toBeInTheDocument() })

 it('retains both passing and failing checkpoints for a repeated directed edge', async () => {
   const user = userEvent.setup()
   const e = parseExperiment(record)
   const source = e.initialState, target = `state-v1-${'b'.repeat(64)}`
   e.transitions = [{ stepId: 'first', sequence: 1, source, target, flagId: 1, previous: false, next: true, status: 'confirmed', observation: 'passed' }, { stepId: 'second', sequence: 3, source, target, flagId: 1, previous: false, next: true, status: 'confirmed', observation: 'failed' }]
   render(<EvidenceGraph experiment={e} />)
   expect(screen.getByText('passed / failed')).toBeInTheDocument()
   await user.selectOptions(screen.getByLabelText('State details'), source)
   expect(screen.getByText(/first: flag 1.*checkpoint passed/)).toBeInTheDocument()
   expect(screen.getByText(/second: flag 1.*checkpoint failed/)).toBeInTheDocument()
 })
 it('preserves the selected comparison pair across history pages and binds results to that pair', async () => {
   const user = userEvent.setup()
   const second = '22222222-2222-4222-8222-222222222222'
   vi.stubGlobal('fetch', vi.fn((url: string) => Promise.resolve(new Response(JSON.stringify(url.includes('/compare') ? { comparison_id: uuid, status: 'incomparable', reasons: ['baseline_unverified'], different_invariant_ids: [], different_http_operation_ids: [], business_diverged: null, http_diverged: null } : url.includes('after=') ? { records: [{ ...record, experiment_id: '33333333-3333-4333-8333-333333333333' }], next_after: null } : { records: [record, { ...record, experiment_id: second }], next_after: second }), { status: 200 }))))
   render(<TransitionIntelligencePage />)
   await user.click(await screen.findByRole('radio', { name: `Select bank-schema-first ${uuid}` }))
   await user.click(screen.getByRole('button', { name: `Compare against ${second.slice(0, 8)}` }))
   expect(screen.getAllByRole('radio', { name: `Select bank-schema-first ${uuid}` })[0]).toBeChecked()
   await user.click(screen.getByRole('button', { name: 'Compare recorded histories' }))
   await screen.findByText('incomparable')
   await user.click(screen.getAllByRole('button', { name: 'Next history page' })[0]!)
   await waitFor(() => expect(screen.getAllByText('33333333…33333333').length).toBeGreaterThan(0))
   expect(screen.getByText('incomparable')).toBeInTheDocument()
   expect(screen.getByRole('button', { name: 'Compare recorded histories' })).toBeEnabled()
 })
 it('focuses inspected results and preserves history filters when returning', async () => {
   const user = userEvent.setup()
   vi.stubGlobal('fetch', vi.fn((url: string) => Promise.resolve(new Response(JSON.stringify(url.includes('capabilities') ? { mode: 'controlled', live_integration: 'unverified', live_writes: false, enabled: false, scenario_ids: ['bank-schema-first'] } : { records: [record], next_after: null }), { status: 200 }))))
   render(<ExperimentLabPage/>)
   await user.click(screen.getByRole('tab', { name: 'History' }))
   await user.type(await screen.findByLabelText('Search current page by experiment ID'), uuid)
   await user.click(await screen.findByRole('button', { name: 'Inspect 11111111' }))
   expect(screen.getByRole('region', { name: 'Selected experiment results' })).toHaveFocus()
   await user.click(screen.getByRole('tab', { name: 'History' }))
   expect(screen.getByLabelText('Search current page by experiment ID')).toHaveValue(uuid)
   expect(screen.getByRole('radio')).toBeChecked()
   await user.click(screen.getByRole('button', { name: 'Inspect 11111111' }))
   expect(screen.getByRole('region', { name: 'Selected experiment results' })).toHaveFocus()
 })
 it('reports recorded denominator and overlapping passed/failed evidence without claiming safety', () => { render(<CoverageResults coverage={{ denominator: 384, attempted: ['edge'], confirmed: ['edge'], passed: ['edge'], failed: ['edge'], uncertain: [], untested: [], percentage: 100/384, experimentCount: 2 }} />); expect(screen.getByText('384')).toBeInTheDocument(); expect(screen.getByText('Passed / failed checkpoints: 1 / 1')).toBeInTheDocument(); expect(screen.getByText(/Coverage does not prove production safety/)).toBeInTheDocument() })
})
