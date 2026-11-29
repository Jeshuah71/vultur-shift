import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
  type NodeMouseHandler,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useMemo, useRef } from 'react'
import { RefitOnResize } from '../../../components/graph/RefitOnResize'
import type { StateGraph, TransitionStatus } from '../../../types/stateSpace'
import { shortStateId } from '../stateIdDisplay'
import styles from './ConfigurationGraph.module.css'

interface ConfigurationGraphProps {
  graph: StateGraph
  selectedStateId: string | null
  initialStateId: string | null
  targetStateId: string | null
  onSelectNode: (stateId: string) => void
}

/**
 * Edge color vocabulary. The backend's F06 StateTransition.status is always
 * the literal "possible" — nothing here currently produces untested/
 * passing/failing/unknown data. The legend still shows all five so the
 * visual language is established before a real experiment runner (F10/F11)
 * exists; see TransitionStatus in src/types/stateSpace.ts for why.
 */
const STATUS_COLOR: Record<TransitionStatus, string> = {
  possible: '#94a3b8',
  untested: '#94a3b8',
  unknown: '#94a3b8',
  passing: '#16a34a',
  failing: '#dc2626',
}

const STATUS_LABEL: Record<TransitionStatus, string> = {
  possible: 'Possible (generated, not executed)',
  untested: 'Untested (reachable, no run recorded)',
  passing: 'Observed passing checkpoint',
  failing: 'Observed failing checkpoint',
  unknown: 'Unknown business outcome',
}

/**
 * Lays nodes out by Hamming weight (number of enabled flags): one
 * horizontal layer per weight, like a Hasse diagram of the Boolean lattice.
 * This is a deterministic, meaning-carrying layout (adjacent layers are
 * exactly one flag apart) rather than an arbitrary force simulation, and
 * costs only O(nodes) — appropriate for up to 1024 nodes, this component's
 * shared hard ceiling regardless of whether the graph came from the local
 * preview engine or POST /api/planning/graph.
 */
function layoutNodes(graph: StateGraph): Map<string, { x: number; y: number }> {
  const layers = new Map<number, string[]>()
  for (const [stateId, state] of graph.nodes) {
    const weight = state.assignments.filter(([, value]) => value).length
    const layer = layers.get(weight) ?? []
    layer.push(stateId)
    layers.set(weight, layer)
  }

  const positions = new Map<string, { x: number; y: number }>()
  const layerGapY = 90
  // Default React Flow nodes are 150px wide; allow room between labels.
  const nodeGapX = 210

  for (const [weight, ids] of layers) {
    const width = ids.length * nodeGapX
    ids.forEach((stateId, index) => {
      positions.set(stateId, {
        x: index * nodeGapX - width / 2,
        y: weight * layerGapY,
      })
    })
  }

  return positions
}

export function ConfigurationGraph({
  graph,
  selectedStateId,
  initialStateId,
  targetStateId,
  onSelectNode,
}: ConfigurationGraphProps) {
  const container = useRef<HTMLDivElement>(null)
  const positions = useMemo(() => layoutNodes(graph), [graph])

  const nodes: Node[] = useMemo(
    () =>
      [...graph.nodes.keys()].map((stateId) => {
        const classNames = [styles.node]
        if (stateId === selectedStateId) classNames.push(styles.nodeSelected)
        if (stateId === initialStateId) classNames.push(styles.nodeInitial)
        if (stateId === targetStateId) classNames.push(styles.nodeTarget)

        return {
          id: stateId,
          position: positions.get(stateId) ?? { x: 0, y: 0 },
          data: { label: shortStateId(stateId) },
          className: classNames.join(' '),
          draggable: false,
          connectable: false,
        }
      }),
    [graph, positions, selectedStateId, initialStateId, targetStateId],
  )

  const edges: Edge[] = useMemo(() => {
    const result: Edge[] = []
    for (const outgoing of graph.adjacency.values()) {
      for (const transition of outgoing) {
        result.push({
          // The canonical edge_id (backend/app/graph_models.py) is
          // direction-only (source->target), not flag-qualified — safe as a
          // React key here because F06 guarantees at most one edge per
          // (source, flag) pair, which this id already uniquely identifies.
          id: transition.edgeId,
          source: transition.sourceId,
          target: transition.targetId,
          style: { stroke: STATUS_COLOR[transition.status] },
          markerEnd: { type: MarkerType.ArrowClosed, color: STATUS_COLOR[transition.status] },
        })
      }
    }
    return result
  }, [graph])

  const handleNodeClick: NodeMouseHandler = (_event, node) => onSelectNode(node.id)

  return (
    <div>
      <div className={styles.wrapper} ref={container}>
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodeClick={handleNodeClick}
          nodesDraggable={false}
          nodesConnectable={false}
          fitView
          onlyRenderVisibleElements
        >
          <Background />
          <RefitOnResize container={container} />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
      <div className={styles.legend}>
        {(Object.keys(STATUS_LABEL) as TransitionStatus[]).map((status) => (
          <span key={status} className={styles.legendItem}>
            <span className={styles.legendSwatch} style={{ background: STATUS_COLOR[status] }} />
            {STATUS_LABEL[status]}
          </span>
        ))}
      </div>
    </div>
  )
}
