import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { NetworkError } from '../../../api/client'
import * as planningApi from '../../../api/planning'
import type { FlagRef } from '../flagRef'
import { LiveStateGraphSection } from './LiveStateGraphSection'

vi.mock('../../../api/planning')

const flags: FlagRef[] = [
  { id: 1, name: 'transaction_engine_v2', source: 'manual' },
  { id: 2, name: 'ledger_schema_v2', source: 'manual' },
  { id: 3, name: 'fraud_detection', source: 'manual' },
]

const REAL_GRAPH_RESPONSE = {
  flag_ids: [1, 2, 3],
  node_count: 8,
  edge_count: 24,
  nodes: Array.from({ length: 8 }, (_, i) => ({
    state_id: `state-v1-node${i}`,
    assignments: [
      [1, Boolean(i & 1)],
      [2, Boolean(i & 2)],
      [3, Boolean(i & 4)],
    ] as [number, boolean][],
  })),
  edges: [
    {
      edge_id: 'state-v1-node0->state-v1-node1',
      source_id: 'state-v1-node0',
      target_id: 'state-v1-node1',
      flag_id: 1,
      previous_value: false,
      new_value: true,
      status: 'possible' as const,
    },
  ],
}

describe('LiveStateGraphSection', () => {
  it('shows a loading state, then the backend-generated result with real counts', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue({
      flag_ids: [1, 2, 3],
      state_count: 8,
      states: REAL_GRAPH_RESPONSE.nodes,
    })
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(REAL_GRAPH_RESPONSE)

    render(<LiveStateGraphSection flagIds={[1, 2, 3]} flags={flags} constraintsIgnored={false} />)

    expect(screen.getByText(/Requesting POST/)).toBeInTheDocument()

    await waitFor(() => expect(document.querySelectorAll('.react-flow__node')).toHaveLength(8))
    expect(screen.getByText('POST /api/planning/states', { exact: false })).toBeInTheDocument()
    expect(screen.getAllByText('8').length).toBeGreaterThan(0)
    expect(screen.getByText('24')).toBeInTheDocument()
  })

  it('shows an error with retry on backend unavailability, and retry re-issues the request', async () => {
    vi.mocked(planningApi.getPlanningStates).mockRejectedValue(new NetworkError(new Error('offline')))
    vi.mocked(planningApi.getPlanningGraph).mockRejectedValue(new NetworkError(new Error('offline')))

    render(<LiveStateGraphSection flagIds={[1]} flags={flags} constraintsIgnored={false} />)

    await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument())
    expect(screen.getByRole('alert')).toHaveTextContent('Could not reach the backend')

    vi.mocked(planningApi.getPlanningStates).mockResolvedValue({
      flag_ids: [1],
      state_count: 2,
      states: [],
    })
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue({
      flag_ids: [1],
      node_count: 2,
      edge_count: 1,
      nodes: [],
      edges: [],
    })

    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))

    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
    expect(vi.mocked(planningApi.getPlanningStates)).toHaveBeenCalledTimes(2)
    expect(document.body.textContent).toContain('2 configurations confirmed by')
  })

  it('selecting a node updates the details panel', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue({
      flag_ids: [1, 2, 3],
      state_count: 8,
      states: REAL_GRAPH_RESPONSE.nodes,
    })
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(REAL_GRAPH_RESPONSE)

    render(<LiveStateGraphSection flagIds={[1, 2, 3]} flags={flags} constraintsIgnored={false} />)

    await waitFor(() => expect(document.querySelectorAll('.react-flow__node')).toHaveLength(8))
    expect(screen.getByText('Select a node in the graph or table to see its configuration and transitions.')).toBeInTheDocument()

    const [firstNode] = document.querySelectorAll('.react-flow__node')
    fireEvent.click(firstNode!)

    expect(await screen.findByText('Configuration')).toBeInTheDocument()
  })

  it('discloses that declared constraints are not applied to the live graph', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue({
      flag_ids: [1, 2, 3],
      state_count: 8,
      states: REAL_GRAPH_RESPONSE.nodes,
    })
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(REAL_GRAPH_RESPONSE)

    const { rerender } = render(
      <LiveStateGraphSection flagIds={[1, 2, 3]} flags={flags} constraintsIgnored={false} />,
    )
    await waitFor(() => expect(document.querySelectorAll('.react-flow__node')).toHaveLength(8))
    expect(screen.queryByText(/not applied here/)).not.toBeInTheDocument()

    rerender(<LiveStateGraphSection flagIds={[1, 2, 3]} flags={flags} constraintsIgnored={true} />)
    expect(screen.getByText(/not applied here/)).toBeInTheDocument()
  })

  it('never shows a "Set initial"/"Set target" action — F09 sequences remain preview-only', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue({
      flag_ids: [1, 2, 3],
      state_count: 8,
      states: REAL_GRAPH_RESPONSE.nodes,
    })
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(REAL_GRAPH_RESPONSE)

    render(<LiveStateGraphSection flagIds={[1, 2, 3]} flags={flags} constraintsIgnored={false} />)

    await waitFor(() => expect(document.querySelectorAll('.react-flow__node')).toHaveLength(8))
    expect(screen.queryByRole('button', { name: 'Set initial' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Set target' })).not.toBeInTheDocument()
  })
})
