import { useState } from 'react'
import type { Experiment } from '../../api/experiments'
import { ArtifactPicker } from './ArtifactPicker'
import { HistoryPicker } from './HistoryPicker'
import { ResultSummary } from './ResultSummary'
import { getCapabilities } from '../../api/experiments'
import { useAsync } from '../../api/useAsync'
import { intelligence, type EvidenceDocument } from '../../api/intelligence'
import { Button, Card, Input } from '../../components/ui'
import { Evidence, Feedback, ids, useEvidenceAction, validId } from './shared'
import { ResultRegion, WorkspaceTabs } from '../../components/workspace/Workspace'
import styles from './Intelligence.module.css'

export function FaultIntelligencePage() {
  const [tab, setTab] = useState('fingerprint')
  const [reportKind, setReportKind] = useState('replays')
  const [reportId, setReportId] = useState('')
  const [source, setSource] = useState('')
  const [original, setOriginal] = useState<Experiment | null>(null)
  const [right, setRight] = useState('')
  const [selection, setSelection] = useState('')
  const [attempts, setAttempts] = useState(12)
  const [seconds, setSeconds] = useState(30)
  const capability = useAsync(signal => getCapabilities(signal), [])
  const executionEnabled = capability.status === 'success' && capability.data.enabled
  const action = useEvidenceAction<EvidenceDocument>()
  const selected = ids(selection)
  const ready = validId(source) && !action.busy
  function run(operation: (signal: AbortSignal) => Promise<EvidenceDocument>) {
    return action.run(operation, `Submitted inputs — source: ${source || 'none'}; comparison: ${right || 'none'}; group selection: ${selection || 'none'}; minimization budget: ${attempts} attempts / ${seconds}s.`)
  }
  return <div className={styles.page}>
    <header><h1>Fault Intelligence</h1><p>Investigate recorded failures, compare evidence and explicitly reproduce a controlled scenario. Matching fingerprints group signatures; they do not establish identical root causes.</p></header>
    <p role="status">{executionEnabled ? 'Controlled execution is enabled by the backend operator.' : 'Controlled execution is unavailable until the backend confirms its opt-in capability. Read-only inspection remains available.'}</p>
    <Card title="Selected source experiment"><div className={styles.form}>
      <HistoryPicker selectedIds={[source]} disabled={action.busy} onCompare={record => setRight(record.id)} onSelect={record => { setSource(record.id); setOriginal(record) }}/>
      {original && original.id === source && <section><h4>Original failure · {original.scenario}</h4><p>{original.execution} / {original.code}; restoration: {original.recovery}. Cohort: {original.cohort}.</p>{original.invariants.map(invariant => <section key={invariant.id}><h4>{invariant.id}: {invariant.outcome}</h4><ul>{invariant.checks.map(check => <li key={check.id}>{check.id}: {check.outcome} / {check.code}; {check.checked} checked, {check.violations ?? 'unknown'} violations.</li>)}</ul></section>)}</section>}
      <Input label="Source experiment UUID" value={source} onChange={e => setSource(e.target.value.trim())} />
    </div></Card>
    <WorkspaceTabs label="Failure investigation" value={tab} onChange={setTab} tabs={[
      { id: 'fingerprint', label: 'Fingerprint & replay', content: <Card title="Original failure and provenance"><div className={styles.form}>
      <div className={styles.row}><Button disabled={!ready} onClick={() => void run(s => intelligence(`${source}/fingerprint`, { category: 'string', tokens: 'array' }, undefined, s))}>Inspect failure fingerprint</Button>
      <Button variant="secondary" disabled={!ready} onClick={() => void run(s => intelligence(source, { experiment_id: 'string', invariants: 'array', transitions: 'array' }, undefined, s))}>Inspect original failure</Button></div>
      <p>Structured invariant check IDs, error classes and unevaluable outcomes remain distinct in the recorded evidence below. Replay requires a trusted declaration, matching verified baseline and verified restoration; reopening history does not grant execution authority.</p>
      <Button disabled={!ready || !executionEnabled} onClick={() => void run(s => intelligence(`${source}/replay`, { replay_id: 'string', source_experiment_id: 'string', replay_experiment_id: 'string', status: 'string', baseline_match: 'boolean', configuration_match: 'boolean', workload_match: 'boolean', recovery_verified: 'boolean' }, {}, s))}>Run controlled failure replay</Button>
    </div></Card> },
      { id: 'minimize', label: 'Minimization', content: <Card title="Bounded failure minimization"><div className={styles.form}>
      <p>Explicitly reruns candidates from a reset baseline. Results show the best observed reduction within the budget, never guaranteed global minimality.</p>
      <div className={styles.row}><Input label="Maximum execution attempts (1–16)" type="number" min={1} max={16} value={attempts} onChange={e => setAttempts(Number(e.target.value))}/><Input label="Maximum seconds (1–60)" type="number" min={1} max={60} value={seconds} onChange={e => setSeconds(Number(e.target.value))}/></div>
      <Button disabled={!ready || !executionEnabled || !Number.isInteger(attempts) || attempts < 1 || attempts > 16 || !Number.isInteger(seconds) || seconds < 1 || seconds > 60} onClick={() => void run(s => intelligence(`${source}/minimize`, { minimization_id: 'string', source_experiment_id: 'string', best_experiment_id: 'string', original_step_count: 'number', reduced_step_count: 'number', execution_attempts: 'number', attempts: 'array', retained_step_ids: 'array', budget_exhausted: 'boolean' }, { max_attempts: attempts, max_seconds: seconds }, s))}>Run bounded minimization</Button>
    </div></Card> },
      { id: 'diff', label: 'Groups & differences', content: <Card title="Recurring groups and experiment differences"><div className={styles.form}>
      <Button variant="secondary" disabled={!validId(source) || action.busy} onClick={() => setSelection(previous => [...new Set([...ids(previous), source])].slice(0, 50).join(', '))}>Add source experiment to failure groups</Button>
      <Input label="Experiment UUIDs to group (comma separated, 1–50)" value={selection} onChange={e => setSelection(e.target.value)}/>
      <Button disabled={action.busy || selected.length < 1 || selected.length > 50 || new Set(selected).size !== selected.length || !selected.every(validId)} onClick={() => void run(s => intelligence('failures/group', { groups: 'array', without_failure_ids: 'array' }, { experiment_ids: selected }, s))}>Group recorded failures</Button>
      <Input label="Right experiment UUID for comparison" value={right} onChange={e => setRight(e.target.value.trim())}/>
      <Button disabled={!ready || !validId(right)} onClick={() => void run(s => intelligence('diff', { left_id: 'string', right_id: 'string', context_match: 'boolean', transition_order_changed: 'boolean', http_differences: 'array', invariant_differences: 'array', assertion_differences: 'array', limitations: 'array' }, { left_id: source, right_id: right }, s))}>Compare configurations and experiments</Button>
    </div></Card> }
      ,{ id: 'reports', label: 'Recorded reports', content: <Card title="Open recorded investigation"><p>Inspect a persisted report by its identifier. Opening a report never reruns the experiment.</p><div className={styles.form}><label>Report kind<select name="report_kind" value={reportKind} onChange={event => { setReportKind(event.target.value); setReportId('') }}><option value="replays">Failure replay</option><option value="minimizations">Bounded minimization</option></select></label><ArtifactPicker key={reportKind} kind={reportKind === 'replays' ? 'replay' : 'minimization'} selected={reportId} onSelect={setReportId} disabled={action.busy}/><Input label="Recorded investigation report UUID" value={reportId} onChange={event => setReportId(event.target.value.trim())}/><Button disabled={action.busy || !validId(reportId)} onClick={() => void action.run(signal => intelligence(`${reportKind}/${reportId}`, reportKind === 'replays' ? { replay_id: 'string', source_experiment_id: 'string', replay_experiment_id: 'string', status: 'string', baseline_match: 'boolean', configuration_match: 'boolean', workload_match: 'boolean', recovery_verified: 'boolean' } : { minimization_id: 'string', source_experiment_id: 'string', best_experiment_id: 'string', original_step_count: 'number', reduced_step_count: 'number', execution_attempts: 'number', attempts: 'array', retained_step_ids: 'array', budget_exhausted: 'boolean' }, undefined, signal), `Recorded report: ${reportKind}/${reportId}. Read-only inspection.`)}>Open recorded investigation report</Button></div></Card> }
    ]}/>
    <Feedback busy={action.busy} error={action.error}/>
    {action.result && <ResultRegion label="Failure investigation result" identity={action.result}><Card title="Backend evidence"><p data-testid="submitted-context">{action.context}</p><p className={styles.status}>{String(action.result.status ?? action.result.category ?? action.result.mode ?? 'Recorded result')}</p>{typeof action.result.original_step_count === 'number' && <p>Original scenario: {action.result.original_step_count} steps. Best observed scenario: {String(action.result.reduced_step_count)} steps. Executions: {String(action.result.execution_attempts)}. Budget exhausted: {String(action.result.budget_exhausted)}.</p>}{typeof action.result.fingerprint === 'string' && <p>Deterministic fingerprint: <code>{action.result.fingerprint}</code></p>}
      {typeof action.result.source_experiment_id === 'string' && <p>Original experiment: <code>{action.result.source_experiment_id}</code></p>}
      {typeof action.result.replay_experiment_id === 'string' && <p>Replay experiment: <code>{action.result.replay_experiment_id}</code>. Baseline match: {String(action.result.baseline_match)}. Configuration match: {String(action.result.configuration_match)}. Workload match: {String(action.result.workload_match)}. Restoration verified: {String(action.result.recovery_verified)}.</p>}
      {typeof action.result.best_experiment_id === 'string' && <p>Best observed experiment: <code>{action.result.best_experiment_id}</code>. Retained ordered steps: {Array.isArray(action.result.retained_step_ids) ? action.result.retained_step_ids.join(' → ') : 'unavailable'}. Observed reduction only; global minimality is unverified.</p>}
      <ResultSummary result={action.result}/><Evidence value={action.result} label="Structured result, invariant violations, provenance and limitations"/></Card></ResultRegion>}
  </div>
}
export default FaultIntelligencePage
