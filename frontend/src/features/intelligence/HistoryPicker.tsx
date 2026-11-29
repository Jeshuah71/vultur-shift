import { useId, useState } from 'react'
import { getHistory, type Experiment } from '../../api/experiments'
import { useAsync } from '../../api/useAsync'
import { Button, EmptyState, ErrorState, Input } from '../../components/ui'
import { Help, Identifier } from '../../components/workspace/Workspace'
import styles from './Intelligence.module.css'

export function HistoryPicker({ selectedIds, onSelect, multiple = false, disabled = false, onCompare, onInspect, comparisonId, revision = 0 }: { selectedIds: string[]; onSelect: (record: Experiment, selected: boolean) => void; multiple?: boolean; disabled?: boolean; onCompare?: (record: Experiment) => void; onInspect?: (record: Experiment) => void; revision?: number; comparisonId?: string }) {
  const [after, setAfter] = useState<string | undefined>()
  const [search, setSearch] = useState(''), [scenario, setScenario] = useState(''), [outcome, setOutcome] = useState(''), [purpose, setPurpose] = useState('')
  const name = useId()
  const history = useAsync(signal => getHistory(after, signal), [after, revision])
  const records = history.status === 'success' ? history.data.records : []
  const visible = records.filter(record => record.id.toLowerCase().includes(search.trim().toLowerCase()) && (!scenario || record.scenario === scenario) && (!outcome || record.execution === outcome) && (!purpose || record.purpose === purpose))
  return <section aria-label="Recorded experiment picker"><p>Choose persisted evidence (20 records per page). Selections remain available across pages.</p>
    <Help label="History filters">Search and filters apply only to the loaded page, not the entire database. History uses UUID keyset order, not chronological order. Selected records remain selected when filtered out.</Help>
    <div className={styles.filters}>
      <Input label="Search current page by experiment ID" value={search} onChange={event => setSearch(event.target.value)}/>
      <label>Scenario<select name={`${name}-scenario`} value={scenario} onChange={e => setScenario(e.target.value)}><option value="">All scenarios on page</option>{[...new Set(records.map(r => r.scenario))].map(value => <option key={value}>{value}</option>)}</select></label>
      <label>Outcome<select name={`${name}-outcome`} value={outcome} onChange={e => setOutcome(e.target.value)}><option value="">All outcomes</option>{['completed', 'failed', 'blocked', 'unknown', 'cancelled'].map(value => <option key={value}>{value}</option>)}</select></label>
      <label>Purpose<select name={`${name}-purpose`} value={purpose} onChange={e => setPurpose(e.target.value)}><option value="">All purposes</option><option value="original">Original experiments</option><option value="replay">Replays</option><option value="minimization">Minimization attempts</option><option value="path_validation">Path validations</option></select></label>
    </div>
    <p role="status">{selectedIds.filter(Boolean).length} selected · {visible.length} of {records.length} loaded records shown</p>
    {history.status === 'loading' && <p role="status">Loading recorded experiments…</p>}
    {history.status === 'error' && <ErrorState message={history.message} onRetry={history.reload}/>}
    {history.status === 'success' && <>{!records.length ? <EmptyState title="No recorded experiments on this page"/> : !visible.length && <EmptyState title="No loaded records match these filters"><Button variant="ghost" onClick={() => { setSearch(''); setScenario(''); setOutcome(''); setPurpose('') }}>Clear filters</Button></EmptyState>}<div className={styles.scroll} tabIndex={0} role="region" aria-label="Experiment evidence table"><table><thead><tr><th>Select</th><th>Scenario / cohort</th><th>Execution / restoration</th><th>Experiment</th>{onInspect && <th>Results</th>}{onCompare && <th>Comparison</th>}</tr></thead><tbody>{visible.map(record => <tr key={record.id} data-selected={selectedIds.includes(record.id) || comparisonId === record.id}><td><input aria-label={`Select ${record.scenario} ${record.id}`} type={multiple ? 'checkbox' : 'radio'} name={name} disabled={disabled} checked={selectedIds.includes(record.id)} onChange={event => onSelect(record, event.target.checked)}/></td><td>{record.scenario}<br/>{record.cohort}<br/><small>{record.purpose}</small></td><td>{record.execution} / {record.recovery}</td><td><Identifier value={record.id} label="experiment ID"/></td>{onInspect && <td><Button variant="ghost" disabled={disabled} onClick={() => onInspect(record)}>Inspect {record.id.slice(0, 8)}</Button></td>}{onCompare && <td><Button variant="ghost" disabled={disabled} aria-pressed={comparisonId === record.id} onClick={() => onCompare(record)}>Compare against {record.id.slice(0, 8)}</Button></td>}</tr>)}</tbody></table></div><div className={styles.row}><Button variant="secondary" disabled={!after || disabled} onClick={() => setAfter(undefined)}>First history page</Button><Button variant="secondary" disabled={!history.data.nextAfter || disabled} onClick={() => setAfter(history.data.nextAfter ?? undefined)}>Next history page</Button><Button variant="ghost" disabled={disabled} onClick={history.reload}>Refresh recorded evidence</Button></div></>}
  </section>
}
