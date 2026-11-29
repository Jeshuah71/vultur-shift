import { useRef, useState } from 'react'
import { Background, Controls, MarkerType, ReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import type { Experiment } from '../../api/experiments'
import { RefitOnResize } from '../../components/graph/RefitOnResize'
import { Card, EmptyState } from '../../components/ui'
import { Help, Identifier, WorkspaceTabs } from '../../components/workspace/Workspace'
import styles from './Experiments.module.css'
export function EvidenceGraph({ experiment }: { experiment: Experiment }) {
  const canvas = useRef<HTMLDivElement>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [selectedEdge, setSelectedEdge] = useState<string | null>(null)
  const ids = [...new Set([experiment.initialState, ...experiment.transitions.flatMap(t => [t.source, t.target])])]
  const colors = { passed: 'var(--color-passed)', failed: 'var(--color-failed)', unknown: 'var(--color-untested)' }
  const grouped = new Map<string, Experiment['transitions']>()
  for (const transition of experiment.transitions) {
    const edgeId = `${transition.source}->${transition.target}`
    grouped.set(edgeId, [...(grouped.get(edgeId) ?? []), transition])
  }
  const edges = [...grouped].map(([id, attempts]) => {
    const first = attempts[0]!
    const observations = [...new Set(attempts.map(t => t.observation))]
    const color = observations.length === 1 ? colors[observations[0]!] : 'var(--color-warning)'
    return { id, source: first.source, target: first.target, label: attempts.map(t => t.observation).join(' / '), ariaLabel: attempts.map(t => `${t.stepId}: ${t.status} / ${t.observation}`).join('; '), style: { stroke: color }, markerEnd: { type: MarkerType.ArrowClosed } }
  })
  return <Card title="Recorded directed transitions"><p>Passed / failed labels are downstream business checkpoints. Confirmed configuration changes can still have unknown business outcomes.</p><p>Repeated directed edges retain every observed outcome; mixed outcomes use a warning color. Select either state to inspect every recorded attempt.</p><div className={styles.graph} ref={canvas}><ReactFlow nodes={ids.map((id, index) => ({ id, position: { x: index * 210, y: (index % 2) * 80 }, data: { label: `${id === experiment.initialState ? 'Initial' : `State ${index}`} · ${id.slice(-8)}` }, draggable: false, connectable: false }))} edges={edges} onNodeClick={(_, node) => { setSelected(node.id); setSelectedEdge(null) }} onEdgeClick={(_, edge) => { setSelectedEdge(edge.id); setSelected(null) }} nodesDraggable={false} nodesConnectable={false} fitView onlyRenderVisibleElements><Background /><RefitOnResize container={canvas} /><Controls showInteractive={false} /></ReactFlow></div><Help label="Graph evidence">Arrows preserve direction. Passed and failed describe downstream business checkpoints; unknown means no checkpoint established an outcome. A confirmed change alone is not a passing test. Mixed observations use a warning color and retain all attempts.</Help><label>Transition details<select name="edge_id" value={selectedEdge ?? ''} onChange={e => { setSelectedEdge(e.target.value || null); setSelected(null) }}><option value="">Select a directed edge</option>{[...grouped].map(([id, attempts], index) => <option key={id} value={id}>Edge {index + 1}: {attempts.map(t => t.observation).join(' / ')}</option>)}</select></label>{selectedEdge && <div className={styles.break}>{grouped.get(selectedEdge)?.map(t => <p key={t.stepId}>{t.stepId}: flag {t.flagId}, {String(t.previous)} → {String(t.next)}; {t.status}, checkpoint {t.observation}</p>)}</div>}<label>State details<select name="state_id" value={selected ?? ''} onChange={e => setSelected(e.target.value || null)}><option value="">Select a recorded state</option>{ids.map(id => <option key={id} value={id}>{id}</option>)}</select></label>{selected && <div className={styles.break}><strong>{selected}</strong>{experiment.transitions.filter(t => t.source === selected || t.target === selected).map(t => <p key={t.stepId}>{t.stepId}: flag {t.flagId}, {String(t.previous)} → {String(t.next)}; {t.status}, checkpoint {t.observation}</p>)}</div>}</Card>
}
export function ExecutionTimeline({ experiment }: { experiment: Experiment }) {
  const phase = (kind: string) => /recovery|restoration|run_finished/.test(kind) ? 'Recovery & completion' : /snapshot|journal|baseline|run_started/.test(kind) ? 'Preparation' : /http|invariant/.test(kind) ? 'Workload & checks' : 'Configuration changes'
  return <Card title="Execution timeline"><p>Original event order is preserved. Elapsed time uses the monotonic run clock; wall-clock start and completion appear in Summary.</p>{experiment.chronology.length ? <ol className={styles.timeline}>{experiment.chronology.map((event, index) => <li key={event.sequence}>{(index === 0 || phase(event.kind) !== phase(experiment.chronology[index - 1]!.kind)) && <h4>{phase(event.kind)}</h4>}<time>+{event.elapsed.toFixed(3)}s</time> <strong>{event.kind}</strong> {event.stepId ?? ''}<small> · event {event.sequence}</small></li>)}</ol> : <EmptyState title="No chronology recorded"/>}<details><summary>Exact ordered event evidence</summary><pre>{JSON.stringify(experiment.chronology, null, 2)}</pre></details></Card>
}
export function ExperimentDetails({ experiment: e }: { experiment: Experiment }) {
  const [view, setView] = useState('summary')
  return <WorkspaceTabs label="Recorded experiment views" value={view} onChange={setView} tabs={[
    { id: 'summary', label: 'Summary', content: <Card title="Recorded experiment"><dl className={styles.facts}><dt>Experiment</dt><dd><Identifier value={e.id} label="experiment ID"/></dd><dt>Scenario / cohort</dt><dd>{e.scenario} / {e.cohort}</dd><dt>Execution</dt><dd>{e.execution} · {e.code}</dd><dt>Restoration</dt><dd>{e.recovery}</dd><dt>Application reset</dt><dd>{e.reset} (separate from flag restoration)</dd><dt>Baseline / final configuration</dt><dd>{e.baselineVerified ? 'verified' : 'unverified'} / {e.finalVerified ? 'verified' : 'unverified'}</dd><dt>Provenance</dt><dd>{e.purpose}{e.sourceId ? ` from ${e.sourceId}` : ''}</dd><dt>Started / completed</dt><dd>{e.startedAt} / {e.completedAt}</dd></dl><p>Controlled local adapter evidence. Live Flagsmith integration remains unverified. Restoration does not repair application data.</p></Card> },
    { id: 'graph', label: 'Interactive graph', content: <EvidenceGraph key={e.id} experiment={e} /> },
    { id: 'timeline', label: 'Timeline', content: <ExecutionTimeline experiment={e}/> },
    { id: 'http', label: 'HTTP assertions', content: <Card title="HTTP assertions"><div className={styles.scroll}><table><thead><tr><th>Position / operation</th><th>Outcome</th><th>HTTP</th><th>Duration</th><th>Failed assertion IDs</th></tr></thead><tbody>{e.http.map(h => <tr key={h.id}><td>{h.sequence} · {h.id}</td><td>{h.status} / {h.code}</td><td>{h.statusCode ?? 'No response'}</td><td>{h.duration.toFixed(3)}s</td><td>{h.failedIds.join(', ') || 'None recorded'}</td></tr>)}</tbody></table></div></Card> },
    { id: 'invariants', label: 'Business invariants', content: <Card title="Invariant results"><p>HTTP success alone does not establish business correctness. Unevaluable checks remain uncertain.</p>{e.invariants.length ? e.invariants.map(i => <section key={i.id}><h4>{i.id}: {i.outcome}</h4><div className={styles.scroll}><table><thead><tr><th>Check</th><th>Outcome / code</th><th>Checked comparisons</th><th>Violations</th></tr></thead><tbody>{i.checks.map(c => <tr key={c.id}><td>{c.id}</td><td>{c.outcome} / {c.code}</td><td>{c.checked}</td><td>{c.violations ?? 'Unknown'}</td></tr>)}</tbody></table></div></section>) : <EmptyState title="No invariant evidence recorded" />}</Card> }
  ]}/>
}
