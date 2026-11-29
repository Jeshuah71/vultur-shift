import { useState } from 'react'
import { getCapabilities, runExperiment, type Experiment, type ScenarioId } from '../../api/experiments'
import { useAsync } from '../../api/useAsync'
import { Button, Card, EmptyState, ErrorState } from '../../components/ui'
import { Help, ResultRegion, WorkspaceTabs } from '../../components/workspace/Workspace'
import { HistoryPicker } from '../intelligence/HistoryPicker'
import { RemoteConfigurationPanel } from './RemoteConfigurationPanel'
import { ExperimentDetails } from './RecordedEvidence'
import { useExperimentAction as useAction } from './useExperimentAction'
import styles from './Experiments.module.css'
export function ExperimentLabPage() {
  const capability = useAsync(signal => getCapabilities(signal), [])
  const [tab, setTab] = useState('runner')
  const [selected, setSelected] = useState<Experiment | null>(null)
  const [revision, setRevision] = useState(0)
  const [scenario, setScenario] = useState<ScenarioId>('bank-schema-first')
  const action = useAction()
  const inspect = (record: Experiment) => { setSelected({ ...record }); setTab('results') }
  const runner = <Card title="Controlled sequence runner"><p>Choose a server-owned Bank scenario. Both histories start from equivalent fixtures and reach the same final configuration; feature activation order can affect independent business invariants.</p><Help label="Controlled execution">Only the backend can authorize disposable fixtures. Leaving a page cancels the request, not necessarily execution. Inspect history and recovery before retrying an uncertain run. No live Flagsmith writes are enabled.</Help>{capability.status === 'error' && <ErrorState message={capability.message} onRetry={capability.reload}/>} {capability.status === 'loading' && <p role="status">Checking execution capability…</p>}{capability.status === 'success' && <><p>{capability.data.enabled ? 'Controlled lab enabled' : 'Execution disabled: operator must start the opt-in controlled lab.'} · Live writes disabled</p><label>Scenario<select name="scenario_id" disabled={action.busy} value={scenario} onChange={e => setScenario(e.target.value as ScenarioId)}>{capability.data.scenarioIds.map(id => <option key={id}>{id}</option>)}</select></label><Button disabled={!capability.data.enabled || action.busy || !capability.data.scenarioIds.includes(scenario)} onClick={() => void action.execute(signal => runExperiment(scenario, signal), result => { inspect(result); setRevision(previous => previous + 1) })}>Run controlled scenario</Button><p>Run is available only when the controlled backend is enabled, a supported scenario is selected and no request is pending.</p></>}{action.busy && <p role="status">Request in progress. Do not repeat execution; a disconnected request can have an uncertain outcome.</p>}{action.error && <ErrorState message={action.error}/>}</Card>
  return <div className={styles.stack}><header><h1>Experiment Lab</h1><p>Execute isolated scenarios, inspect business evidence and browse immutable histories.</p></header>{action.busy && tab !== 'runner' && <p role="status">A controlled execution request is pending. Do not repeat it; inspect recovery if the outcome becomes uncertain.</p>}{action.error && tab !== 'runner' && <ErrorState message={action.error}/>}<WorkspaceTabs label="Experiment Lab workflows" value={tab} onChange={setTab} tabs={[
    { id: 'runner', label: 'Scenarios & runner', content: runner },
    { id: 'history', label: 'History', content: <Card title="Experiment history"><HistoryPicker revision={revision} selectedIds={selected ? [selected.id] : []} disabled={action.busy} onSelect={record => setSelected(record)} onInspect={inspect}/></Card> },
    { id: 'results', label: 'Results', content: selected ? <ResultRegion label="Selected experiment results" identity={selected}><ExperimentDetails key={selected.id} experiment={selected}/></ResultRegion> : <EmptyState title="Select a recorded experiment"><p>Open History to inspect existing evidence, or explicitly run an authorized scenario.</p><Button variant="secondary" onClick={() => setTab('history')}>Browse experiment history</Button></EmptyState> },
    { id: 'remote', label: 'Remote configuration', content: <RemoteConfigurationPanel/> },
  ]}/></div>
}
