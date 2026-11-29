import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { NetworkError } from '../../../api/client'
import * as planningApi from '../../../api/planning'
import type { ConstraintSet } from '../../../types/stateSpace'
import type { FlagRef } from '../flagRef'
import { LiveStateGraphSection } from './LiveStateGraphSection'

vi.mock('../../../api/planning')

const flags: FlagRef[] = [
  { id: 1, name: 'transaction_engine_v2', source: 'manual' },
  { id: 2, name: 'ledger_schema_v2', source: 'manual' },
  { id: 3, name: 'fraud_detection', source: 'manual' },
]

const NO_CONSTRAINTS: ConstraintSet = { rules: [] }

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

function renderSection(overrides: Partial<Parameters<typeof LiveStateGraphSection>[0]> = {}) {
  return render(
    <LiveStateGraphSection
      flagIds={[1, 2, 3]}
      flags={flags}
      constraints={NO_CONSTRAINTS}
      initialStateId={null}
      targetStateId={null}
      onSetInitial={vi.fn()}
      onSetTarget={vi.fn()}
      {...overrides}
    />,
  )
}

describe('LiveStateGraphSection', () => {
  it('shows a loading state, then the backend-generated result with real counts', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue({
      flag_ids: [1, 2, 3],
      state_count: 8,
      states: REAL_GRAPH_RESPONSE.nodes,
    })
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(REAL_GRAPH_RESPONSE)

    renderSection()

    expect(screen.getByText(/Requesting POST/)).toBeInTheDocument()

    await waitFor(() => expect(document.querySelectorAll('.react-flow__node')).toHaveLength(8))
    expect(screen.getByText('POST /api/planning/states', { exact: false })).toBeInTheDocument()
    expect(screen.getAllByText('8').length).toBeGreaterThan(0)
    expect(screen.getByText('24')).toBeInTheDocument()
  })

  it('forwards the declared constraints in the graph request body', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue({
      flag_ids: [1, 2],
      state_count: 4,
      states: [],
    })
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue({
      flag_ids: [1, 2],
      node_count: 3,
      edge_count: 4,
      nodes: [],
      edges: [],
    })

    const constraints: ConstraintSet = {
      rules: [{ ruleId: 'impl1', kind: 'forbid', conditions: [{ flagId: 1, value: true }, { flagId: 2, value: false }] }],
    }
    renderSection({ flagIds: [1, 2], constraints })

    await waitFor(() =>
      expect(planningApi.getPlanningGraph).toHaveBeenCalledWith(
        expect.objectContaining({
          flag_ids: [1, 2],
          constraints: {
            rules: [
              {
                rule_id: 'impl1',
                kind: 'forbid',
                conditions: [
                  { flag_id: 1, value: true },
                  { flag_id: 2, value: false },
                ],
              },
            ],
          },
        }),
        expect.anything(),
      ),
    )
  })

  it('shows an error with retry on backend unavailability, and retry re-issues the request', async () => {
    vi.mocked(planningApi.getPlanningStates).mockRejectedValue(new NetworkError(new Error('offline')))
    vi.mocked(planningApi.getPlanningGraph).mockRejectedValue(new NetworkError(new Error('offline')))

    renderSection({ flagIds: [1] })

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

    renderSection()

    await waitFor(() => expect(document.querySelectorAll('.react-flow__node')).toHaveLength(8))
    expect(screen.getByText('Select a node in the graph or table to see its configuration and transitions.')).toBeInTheDocument()

    const [firstNode] = document.querySelectorAll('.react-flow__node')
    fireEvent.click(firstNode!)

    expect(await screen.findByText('Configuration')).toBeInTheDocument()
  })

  it('shows "Set initial"/"Set target" actions using the real canonical state id — F09 now has a live endpoint', async () => {
    vi.mocked(planningApi.getPlanningStates).mockResolvedValue({
      flag_ids: [1, 2, 3],
      state_count: 8,
      states: REAL_GRAPH_RESPONSE.nodes,
    })
    vi.mocked(planningApi.getPlanningGraph).mockResolvedValue(REAL_GRAPH_RESPONSE)

    const onSetInitial = vi.fn()
    renderSection({ onSetInitial })

    await waitFor(() => expect(document.querySelectorAll('.react-flow__node')).toHaveLength(8))
    const setInitialButtons = screen.getAllByRole('button', { name: 'Set initial' })
    expect(setInitialButtons.length).toBeGreaterThan(0)

    fireEvent.click(setInitialButtons[0]!)
    expect(onSetInitial).toHaveBeenCalledWith('state-v1-node0')
  })
})
