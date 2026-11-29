import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup } from '@testing-library/react'
import { ExperimentLabPage, CoverageResults, ExperimentDetails, EvidenceGraph } from './ExperimentLabPage'
import { parseExperiment } from '../../api/experiments'
import { record, uuid } from './testFixture'
import userEvent from '@testing-library/user-event'
vi.mock('@xyflow/react', () => ({ ReactFlow: ({ edges }: { edges: { id: string; label: string }[] }) => <div>Recorded graph{edges.map(edge => <span key={edge.id}>{edge.label}</span>)}</div>, Controls: () => null, Background: () => null, MarkerType: { ArrowClosed: 'arrow' } }))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
describe('Experiment Lab', () => {
 it('does not execute on mount and disables unavailable execution', async () => { const fetcher = vi.fn((url: string) => Promise.resolve(new Response(JSON.stringify(url.includes('capabilities') ? { mode: 'controlled', live_integration: 'unverified', live_writes: false, enabled: false, scenario_ids: ['bank-schema-first'] } : { records: [], next_after: null }), { status: 200 }))); vi.stubGlobal('fetch', fetcher); render(<ExperimentLabPage />); expect(await screen.findByRole('button', { name: 'Run controlled scenario' })).toBeDisabled(); expect(await screen.findByText('No experiments on this page')).toBeInTheDocument(); expect(fetcher.mock.calls.every(call => call.length === 1 || !JSON.stringify(call).includes('POST'))).toBe(true) })
 it('renders actual chronology, uncertain invariant checks and separate recovery', () => { render(<ExperimentDetails experiment={parseExperiment(record)} />); expect(screen.getByText('run_started')).toBeInTheDocument(); expect(screen.getByText('Unknown')).toBeInTheDocument(); expect(screen.getByText('unevaluable / missing_observation')).toBeInTheDocument(); expect(screen.getByText('verified (separate from flag restoration)')).toBeInTheDocument() })

 it('retains both passing and failing checkpoints for a repeated directed edge', async () => {
   const user = userEvent.setup()
   const e = parseExperiment(record)
   const source = e.initialState, target = `state-v1-${'b'.repeat(64)}`
   e.transitions = [{ stepId: 'first', sequence: 1, source, target, flagId: 1, previous: false, next: true, status: 'confirmed', observation: 'passed' }, { stepId: 'second', sequence: 3, source, target, flagId: 1, previous: false, next: true, status: 'confirmed', observation: 'failed' }]
   render(<EvidenceGraph experiment={e} />)
   expect(screen.getByText('first: confirmed / passed; second: confirmed / failed')).toBeInTheDocument()
   await user.selectOptions(screen.getByLabelText('State details'), source)
   expect(screen.getByText(/first: flag 1.*checkpoint passed/)).toBeInTheDocument()
   expect(screen.getByText(/second: flag 1.*checkpoint failed/)).toBeInTheDocument()
 })
 it('clears comparison selections and result when moving history pages', async () => {
   const user = userEvent.setup()
   const second = '22222222-2222-4222-8222-222222222222'
   vi.stubGlobal('fetch', vi.fn((url: string) => Promise.resolve(new Response(JSON.stringify(url.includes('capabilities') ? { mode: 'controlled', live_integration: 'unverified', live_writes: false, enabled: false, scenario_ids: ['bank-schema-first'] } : url.includes('/compare') ? { comparison_id: uuid, status: 'incomparable', reasons: ['baseline_unverified'], different_invariant_ids: [], different_http_operation_ids: [], business_diverged: null, http_diverged: null } : url.includes('after=') ? { records: [{ ...record, experiment_id: '33333333-3333-4333-8333-333333333333' }], next_after: null } : { records: [record, { ...record, experiment_id: second }], next_after: second }), { status: 200 }))))
   render(<ExperimentLabPage />)
   await screen.findByLabelText('Left experiment')
   await user.selectOptions(screen.getByLabelText('Left experiment'), uuid)
   await user.selectOptions(screen.getByLabelText('Right experiment'), second)
   await user.click(screen.getByRole('button', { name: 'Compare recorded histories' }))
   await screen.findByText('incomparable')
   await user.click(screen.getByRole('button', { name: 'Next page' }))
   await waitFor(() => expect(screen.getByLabelText('Left experiment')).toHaveValue(''))
   expect(screen.getByLabelText('Right experiment')).toHaveValue('')
   expect(screen.queryByText('incomparable')).not.toBeInTheDocument()
   expect(screen.getByRole('button', { name: 'Compare recorded histories' })).toBeDisabled()
 })
 it('reports recorded denominator and overlapping passed/failed evidence without claiming safety', () => { render(<CoverageResults coverage={{ denominator: 384, attempted: ['edge'], confirmed: ['edge'], passed: ['edge'], failed: ['edge'], uncertain: [], untested: [], percentage: 100/384, experimentCount: 2 }} />); expect(screen.getByText('384')).toBeInTheDocument(); expect(screen.getByText('1 / 1')).toBeInTheDocument(); expect(screen.getByText(/Coverage does not prove production safety/)).toBeInTheDocument() })
})
