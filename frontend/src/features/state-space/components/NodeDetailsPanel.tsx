import { Badge } from '../../../components/ui'
import type { StateGraph } from '../../../types/stateSpace'
import { flagLabel, type FlagRef } from '../flagRef'
import { shortStateId } from '../stateIdDisplay'

interface NodeDetailsPanelProps {
  graph: StateGraph
  flags: readonly FlagRef[]
  selectedStateId: string | null
}

export function NodeDetailsPanel({ graph, flags, selectedStateId }: NodeDetailsPanelProps) {
  if (!selectedStateId) {
    return <p>Select a node in the graph or table to see its configuration and transitions.</p>
  }

  const state = graph.nodes.get(selectedStateId)
  if (!state) return <p>This state is not part of the current graph.</p>

  const outgoing = graph.adjacency.get(selectedStateId) ?? []
  const incoming = [...graph.adjacency.values()]
    .flat()
    .filter((transition) => transition.targetId === selectedStateId)

  return (
    <div>
      <h4>Configuration</h4>
      <ul>
        {state.assignments.map(([flagId, value]) => (
          <li key={flagId}>
            {/* "neutral" always: an on/off flag value is not a test outcome. */}
            {flagLabel(flags, flagId)}: <Badge tone="neutral">{value ? 'on' : 'off'}</Badge>
          </li>
        ))}
      </ul>

      <h4>Outgoing transitions ({outgoing.length})</h4>
      {outgoing.length === 0 ? (
        <p>No single-flag change reaches another retained state.</p>
      ) : (
        <ul>
          {outgoing.map((transition) => (
            <li key={transition.targetId + transition.flagId}>
              Flip {flagLabel(flags, transition.flagId)} to {transition.newValue ? 'on' : 'off'} →{' '}
              <Badge tone="untested">{transition.status}</Badge>
            </li>
          ))}
        </ul>
      )}

      <h4>Incoming transitions ({incoming.length})</h4>
      {incoming.length === 0 ? (
        <p>No retained state reaches this one with a single flag change.</p>
      ) : (
        <ul>
          {incoming.map((transition) => (
            <li key={transition.sourceId + transition.flagId}>
              From {shortStateId(transition.sourceId)} by flipping{' '}
              {flagLabel(flags, transition.flagId)}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
