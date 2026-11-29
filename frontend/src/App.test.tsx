import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('Integrated application routes', () => {
  it.each([
    ['/experiment-runner', 'Experiment Lab'],
    ['/transition-intelligence', 'Transition Intelligence'],
    ['/safety-and-recovery', 'Safety and Recovery'],
    ['/fault-intelligence', 'Fault Intelligence'],
    ['/safe-path-discovery', 'Validated Release Planning'],
    ['/distributed-consistency', 'Distributed Consistency'],
    ['/visualization-and-analytics', 'Visualization and Analytics'],
    ['/developer-ecosystem', 'Developer Tools'],
  ])('opens %s when execution is disabled without submitting an experiment', async (path, heading) => {
    const fetcher = vi.fn(async (url: string) => ({
      ok: true,
      json: async () => url.includes('capabilities')
        ? { mode: 'controlled', live_integration: 'unverified', live_writes: false, enabled: false, scenario_ids: ['bank-schema-first', 'bank-engine-first'] }
        : url === '/health' ? { status: 'ok' } : { records: [], next_after: null },
    }))
    vi.stubGlobal('fetch', fetcher)
    render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: heading, level: 1 })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveAttribute('href', '#main-content')
    expect(screen.getByRole('navigation', { name: 'Product modules' })).toBeInTheDocument()
    expect(fetcher.mock.calls.every(call => (call as unknown[])[1] === undefined || ((call as unknown[])[1] as RequestInit).method === 'GET')).toBe(true)
  })
  it('provides an evidence-first guided demo without starting experiments', async () => {
    const fetcher = vi.fn(async () => ({ ok: true, json: async () => ({ enabled: false, status: 'ok', connected: false, code: 'unconfigured' }) }))
    vi.stubGlobal('fetch', fetcher)
    render(<MemoryRouter initialEntries={['/']}><App /></MemoryRouter>)
    expect(await screen.findByText('Guided demo')).toBeInTheDocument()
    for (const label of ['Compare matched banking histories', 'Inspect distributed consistency', 'Inspect safety and restoration evidence', 'Explore CLI, YAML, CI gates and MCP']) {
      expect(screen.getByRole('link', { name: label })).toBeInTheDocument()
    }
    expect(screen.getByText(/does not populate an already running browser laboratory/)).toBeInTheDocument()
    expect(fetcher.mock.calls.every(call => (call as unknown[])[1] === undefined || ((call as unknown[])[1] as RequestInit).method === 'GET')).toBe(true)
  })
  it('shows unavailable backend errors and keeps execution disabled', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
    render(<MemoryRouter initialEntries={['/experiment-runner']}><App /></MemoryRouter>)
    expect((await screen.findAllByText('Could not reach the backend. Is it running on the configured origin?')).length).toBeGreaterThan(0)
    expect(screen.queryByRole('button', { name: 'Run controlled scenario' })).not.toBeInTheDocument()
  })
})
