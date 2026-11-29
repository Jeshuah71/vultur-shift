import { useMemo, useRef, useState } from 'react'
import type { Experiment } from '../../api/experiments'
import { ArtifactPicker } from './ArtifactPicker'
import { HistoryPicker } from './HistoryPicker'
import { ResultSummary } from './ResultSummary'
import { getCapabilities } from '../../api/experiments'
import { useAsync } from '../../api/useAsync'
import { RefitOnResize } from '../../components/graph/RefitOnResize'
import { Background, Controls, MarkerType, ReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { intelligence, releasePlan, type EvidenceDocument, type ReleasePath } from '../../api/intelligence'
import { Button, Card, Input } from '../../components/ui'
import { Evidence, Feedback, ids, useEvidenceAction, validId } from './shared'
import { Help, Identifier, ResultRegion, WorkspaceTabs } from '../../components/workspace/Workspace'
import styles from './Intelligence.module.css'

function PathGraph({ plan }: { plan: ReleasePath }) {
  const canvas = useRef<HTMLDivElement>(null)
  const graph = useMemo(() => {
    const states = [...new Set([plan.initial_state_id, ...plan.steps.map(s => s.target_state_id)])]
    return { nodes: states.map((id, index) => ({ id, position: { x: index * 240, y: 70 }, data: { label: `${index === 0 ? 'Initial' : index === states.length - 1 ? 'Target' : `State ${index}`} · ${id.slice(-8)}` } })), edges: plan.steps.map((step, index) => ({ id: String(index), source: step.source_state_id, target: step.target_state_id, label: `Flag ${step.flag_id}: ${String(step.new_value)}`, markerEnd: { type: MarkerType.ArrowClosed } })) }
  }, [plan])
  return <div className={styles.graph} ref={canvas} aria-label="Directed release path"><ReactFlow nodes={graph.nodes} edges={graph.edges} fitView nodesDraggable={false} nodesConnectable={false}><Background/><RefitOnResize container={canvas}/><Controls/></ReactFlow></div>
}
export function ReleasePlanningPage() {
  const [tab, setTab] = useState('discovery')
  const [planView, setPlanView] = useState('path')
  const capability = useAsync(signal => getCapabilities(signal), [])
  const executionEnabled = capability.status === 'success' && capability.data.enabled
  const [selection, setSelection] = useState('')
  const [records, setRecords] = useState<Experiment[]>([])
  const [initial, setInitial] = useState('')
  const [target, setTarget] = useState('')
  const [lookup, setLookup] = useState('')
  const action = useEvidenceAction<ReleasePath>()
  const risk = useEvidenceAction<EvidenceDocument>()
  const selected = ids(selection)
  const validState = (value: string) => /^state-v1-[0-9a-f]{64}$/.test(value)
  const stateOptions = [...new Set(records.filter(record => selected.includes(record.id)).flatMap(record => [record.initialState, ...(record.finalState ? [record.finalState] : []), ...record.transitions.flatMap(t => [t.source, t.target])]))]
  const plan = action.result
  return <div className={styles.page}>
    <header><h1>Validated Release Planning</h1><p>Discover the shortest tested candidate from observed passing edges, then explicitly validate the complete path from its baseline. All safety remains universally unverified beyond local observations.</p></header>
    <WorkspaceTabs label="Release planning workflows" value={tab} onChange={setTab} tabs={[{ id: 'discovery', label: 'Evidence & discovery', content: <Card title="Evidence-backed path discovery"><div className={styles.form}>
      <HistoryPicker selectedIds={selected} multiple disabled={action.busy} onSelect={(record, checked) => { setRecords(previous => [...previous.filter(item => item.id !== record.id), record]); setSelection(previous => { const current = ids(previous).filter(id => id !== record.id); return (checked ? [...current, record.id] : current).join(', ') }); if (checked && !initial) setInitial(record.initialState); if (checked && !target && record.finalState) setTarget(record.finalState) }}/>
      {stateOptions.length > 0 && <div className={styles.row}>{(['Initial', 'Target'] as const).map(label => <label className={styles.select} key={label}>{label} recorded configuration<select name={label === 'Initial' ? 'initial_state_id' : 'target_state_id'} value={label === 'Initial' ? initial : target} onChange={event => (label === 'Initial' ? setInitial : setTarget)(event.target.value)}><option value="">Choose observed state</option>{stateOptions.map(state => <option value={state} key={state}>{state}</option>)}</select></label>)}</div>}
      <details><summary>Advanced evidence identifiers</summary><Input label="Recorded experiment UUIDs (comma separated, 1–50)" value={selection} onChange={e => setSelection(e.target.value)}/>
      <Input label="Initial configuration state ID" value={initial} onChange={e => setInitial(e.target.value.trim())} hint="Use canonical state-v1 identifiers from recorded experiment evidence."/>
      <Input label="Target configuration state ID" value={target} onChange={e => setTarget(e.target.value.trim())}/>
      </details><Help label="Shortest tested path">Breadth-first search finds the shortest candidate in observed unweighted passing-edge evidence. A candidate is not a validated complete history. Fresh validation is a separate explicit execution.</Help><Button disabled={action.busy || !validState(initial) || !validState(target) || selected.length < 1 || selected.length > 50 || new Set(selected).size !== selected.length || !selected.every(validId)} onClick={() => void action.run(s => releasePlan('shortest-path', { experiment_ids: selected, initial_state_id: initial, target_state_id: target }, s))}>Find shortest tested candidate</Button>
    </div></Card> }, { id: 'lookup', label: 'Recorded release plans', content: <Card title="Open recorded release plan"><div className={styles.form}>
      <ArtifactPicker kind="release_plan" selected={lookup} onSelect={setLookup} disabled={action.busy}/><Input label="Existing release plan UUID" value={lookup} onChange={e => setLookup(e.target.value.trim())}/>
      <Button variant="secondary" disabled={action.busy || !validId(lookup)} onClick={() => void action.run(s => releasePlan(`release-plans/${lookup}`, undefined, s))}>Open recorded plan</Button>
    </div></Card> }]}/>
    <Feedback busy={action.busy} error={action.error}/>
    {plan && <ResultRegion label="Release plan result" identity={plan}><WorkspaceTabs label="Release plan analysis" value={planView} onChange={setPlanView} tabs={[{ id: 'path', label: 'Path evidence', content: <Card title="Path evidence"><p className={styles.status}>{plan.status} · {plan.reason}</p><p>Candidate: assembled passing-edge evidence. Observed complete: an existing passing history. Validated: a fresh complete rerun passed. None establishes universal safety.</p><PathGraph plan={plan}/><ol className={styles.steps}>{plan.steps.map((step, i) => <li key={i}>Flag {step.flag_id}: {String(step.previous_value)} → {String(step.new_value)}<br/>Evidence: {step.evidence_ids.map(id => <Identifier key={id} value={id} label="evidence experiment"/>)}</li>)}</ol><p>Plan</p><Identifier value={plan.plan_id} label="release plan ID"/><Evidence value={plan} label="Complete path, evidence references and validation provenance"/></Card> }, { id: 'risk', label: 'Risk indicators', content: <div><Button variant="secondary" disabled={risk.busy} onClick={() => void risk.run(s => intelligence(`release-plans/${plan.plan_id}/risk`, { plan_id: 'string', experiment_count: 'number', conflicting_edge_ids: 'array', untested_edge_ids: 'array', uncertain_edge_ids: 'array', missing_checkpoint_edge_ids: 'array' }, undefined, s))}>Inspect risk indicators</Button>
      <Feedback busy={risk.busy} error={risk.error}/>{risk.result && risk.result.plan_id === plan.plan_id && <ResultRegion label="Selected release risk evidence" identity={risk.result}><Card title="Risk indicators"><p>Conflicting, failed, unknown, untested and missing-checkpoint edges remain separate. Latencies are observations, not failure probabilities.</p><ResultSummary result={risk.result}/><Evidence value={risk.result} label="Observed risk and coverage limitations"/></Card></ResultRegion>}
    </div> }, { id: 'validate', label: 'Validation & exports', content: <div className={styles.page}>
<div className={styles.row}>
      <Button disabled={action.busy || !executionEnabled || !['candidate', 'observed_complete'].includes(plan.status)} onClick={() => void action.run(s => releasePlan(`release-plans/${plan.plan_id}/validate`, {}, s))}>Run fresh complete path validation</Button>
      <a href={`/api/experiments/release-plans/${plan.plan_id}/export?format=json`} download>Export JSON</a><a href={`/api/experiments/release-plans/${plan.plan_id}/export?format=markdown`} download>Export Markdown</a></div><p>Fresh validation requires the enabled controlled backend and a candidate or previously observed complete path. A validated plan already contains complete-rerun evidence.</p><p>Exports are passive documents. They do not perform configuration changes.</p>      <Card title="Recovery prerequisites and limitations"><ul>{[...plan.prerequisites, ...plan.recovery_considerations, ...plan.limitations].map((line, i) => <li key={i}>{line}</li>)}</ul></Card>
    </div> }]}/></ResultRegion>}
  </div>
}
export default ReleasePlanningPage
