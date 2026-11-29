import { useState } from 'react'
import { getHistory, type Experiment } from '../../api/experiments'
import { useAsync } from '../../api/useAsync'
import { Button, EmptyState, ErrorState } from '../../components/ui'
import styles from './Intelligence.module.css'

export function HistoryPicker({ selectedIds, onSelect, multiple = false, disabled = false, onCompare }: { selectedIds: string[]; onSelect: (record: Experiment, selected: boolean) => void; multiple?: boolean; disabled?: boolean; onCompare?: (record: Experiment) => void }) {
  const [after, setAfter] = useState<string | undefined>()
  const history = useAsync(signal => getHistory(after, signal), [after])
  return <section aria-label="Recorded experiment picker"><p>Choose persisted evidence (20 records per page). Selections remain available across pages.</p>
    {history.status === 'loading' && <p role="status">Loading recorded experiments…</p>}
    {history.status === 'error' && <ErrorState message={history.message} onRetry={history.reload}/>}
    {history.status === 'success' && <>{!history.data.records.length && <EmptyState title="No recorded experiments on this page"/>}<div className={styles.scroll}><table><thead><tr><th>Select</th><th>Scenario / cohort</th><th>Execution / restoration</th><th>Experiment</th>{onCompare && <th>Comparison</th>}</tr></thead><tbody>{history.data.records.map(record => <tr key={record.id}><td><input aria-label={`Select ${record.scenario} ${record.id}`} type={multiple ? 'checkbox' : 'radio'} name={multiple ? 'release-evidence' : 'source-experiment'} disabled={disabled} checked={selectedIds.includes(record.id)} onChange={event => onSelect(record, event.target.checked)}/></td><td>{record.scenario}<br/>{record.cohort}<br/><small>{record.purpose}</small></td><td>{record.execution} / {record.recovery}</td><td><code>{record.id}</code></td>{onCompare && <td><Button variant="ghost" disabled={disabled} onClick={() => onCompare(record)}>Compare against {record.id.slice(0, 8)}</Button></td>}</tr>)}</tbody></table></div><div className={styles.row}><Button variant="secondary" disabled={!after || disabled} onClick={() => setAfter(undefined)}>First history page</Button><Button variant="secondary" disabled={!history.data.nextAfter || disabled} onClick={() => setAfter(history.data.nextAfter ?? undefined)}>Next history page</Button><Button variant="ghost" disabled={disabled} onClick={history.reload}>Refresh recorded evidence</Button></div></>}
  </section>
}
