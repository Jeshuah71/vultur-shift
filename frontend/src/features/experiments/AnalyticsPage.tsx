import { useState } from 'react'
import type { Experiment } from '../../api/experiments'
import { Card, EmptyState } from '../../components/ui'
import { ResultRegion, WorkspaceTabs } from '../../components/workspace/Workspace'
import { HistoryPicker } from '../intelligence/HistoryPicker'
import { CoverageWorkspace } from './CoverageWorkspace'
import { ExperimentDetails } from './RecordedEvidence'
import styles from './Experiments.module.css'
export function AnalyticsPage() {
  const [tab, setTab] = useState('coverage')
  const [selected, setSelected] = useState<Experiment | null>(null)
  return <div className={styles.stack}><header><h1>Visualization and Analytics</h1><p>Explore recorded evidence. Mathematical possibilities, confirmed mutations and passing business checkpoints are different measures.</p></header><WorkspaceTabs label="Evidence analytics" value={tab} onChange={setTab} tabs={[
    { id: 'coverage', label: 'Coverage dashboard', content: <CoverageWorkspace/> },
    { id: 'inspect', label: 'Graph & timeline', content: <div className={styles.stack}><Card title="Choose experiment evidence"><HistoryPicker selectedIds={selected ? [selected.id] : []} onSelect={setSelected} onInspect={record => setSelected({ ...record })}/></Card>{selected ? <ResultRegion label="Analytical experiment evidence" identity={selected}><ExperimentDetails key={selected.id} experiment={selected}/></ResultRegion> : <EmptyState title="Select an experiment to inspect its graph and timeline"/>}</div> },
  ]}/></div>
}
