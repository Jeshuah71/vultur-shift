import { useState } from 'react'
import { getCoverage, type Coverage, type Experiment } from '../../api/experiments'
import { Button, Card, ErrorState } from '../../components/ui'
import { Help, ResultRegion } from '../../components/workspace/Workspace'
import { HistoryPicker } from '../intelligence/HistoryPicker'
import { useExperimentAction as useAction } from './useExperimentAction'
import styles from './Experiments.module.css'
export function CoverageResults({ coverage: c }: { coverage: Coverage }) {
  const failed = new Set(c.failed)
  const conflicts = c.passed.filter(edge => failed.has(edge))
  const metrics = [
    ['Selected experiments', c.experimentCount], ['Possible directed edges (denominator)', c.denominator],
    ['Attempted', c.attempted.length], ['Confirmed effective changes', c.confirmed.length],
    ['Passing checkpoints', c.passed.length], ['Failing checkpoints', c.failed.length],
    ['Conflicting checkpoints', conflicts.length], ['Uncertain', c.uncertain.length], ['Untested', c.untested.length],
  ] as const
  return <Card title="Recorded directed-edge coverage"><Help label="Coverage denominator">Possible directed one-flag transitions in the selected evidence context form the mathematical denominator. Attempted writes, confirmed effective changes and business checkpoints are separate categories. Untested does not mean failed. Generated planning paths do not count as experimental evidence.</Help><dl className={styles.metricGrid}>{metrics.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl><h4>Confirmed mutation coverage: {c.percentage === null ? 'Not applicable' : `${c.percentage.toFixed(3)}%`}</h4>{c.denominator > 0 && <progress aria-label="Confirmed transition coverage" max={c.denominator} value={c.confirmed.length}/>}<p>Passed / failed checkpoints: {c.passed.length} / {c.failed.length}</p><p>An edge may have both passing and failing evidence in different histories. Prefixes without explicit downstream checkpoints remain business-unknown. Coverage does not prove production safety.</p><details><summary>Evidence edge references</summary><pre>{JSON.stringify({ passed: c.passed, failed: c.failed, conflicting: conflicts, uncertain: c.uncertain }, null, 2)}</pre></details></Card>
}
export function CoverageWorkspace() {
  const [records, setRecords] = useState<Experiment[]>([])
  const [coverage, setCoverage] = useState<Coverage | null>(null)
  const action = useAction()
  return <div className={styles.stack}><Card title="Select recorded evidence"><HistoryPicker selectedIds={records.map(e => e.id)} multiple disabled={action.busy} onSelect={(record, checked) => { setRecords(previous => checked ? [...previous.filter(e => e.id !== record.id), record] : previous.filter(e => e.id !== record.id)); setCoverage(null) }}/><p>Selected cohorts: {[...new Set(records.map(e => e.cohort))].join(', ') || 'none'}. The backend rejects incomparable contexts.</p><Button disabled={records.length === 0 || records.length > 50 || action.busy} onClick={() => void action.execute(signal => getCoverage(records.map(e => e.id), signal), setCoverage)}>Calculate coverage from selected evidence</Button>{action.busy && <p role="status">Calculating recorded coverage…</p>}{action.error && <ErrorState message={action.error}/>}</Card>{coverage && <ResultRegion label="Calculated transition coverage" identity={coverage}><CoverageResults coverage={coverage}/></ResultRegion>}</div>
}
