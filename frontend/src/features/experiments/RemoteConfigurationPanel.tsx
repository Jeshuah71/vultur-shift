import { ArtifactPicker } from '../intelligence/ArtifactPicker'
import { useState } from 'react'
import { getCapabilities } from '../../api/experiments'
import { useAsync } from '../../api/useAsync'
import { intelligence, type EvidenceDocument } from '../../api/intelligence'
import { Button, Card, Input } from '../../components/ui'
import { ResultRegion } from '../../components/workspace/Workspace'
import { ResultSummary } from '../intelligence/ResultSummary'
import { Evidence, Feedback, useEvidenceAction, validId } from '../intelligence/shared'
import styles from '../intelligence/Intelligence.module.css'
export function RemoteConfigurationPanel() {
  const [lookup, setLookup] = useState('')
  const [feature, setFeature] = useState('credit_limit')
  const [candidates, setCandidates] = useState('2000')
  const capability = useAsync(signal => getCapabilities(signal), [])
  const executionEnabled = capability.status === 'success' && capability.data.enabled
  const action = useEvidenceAction<EvidenceDocument>()
  const parsed = candidates.split(',').map(v => v.trim())
  const remoteCandidates = parsed.map(v => feature === 'credit_limit' ? { kind: 'integer', value: Number(v) } : feature === 'lab_switch' ? { kind: 'boolean', value: v === 'true' } : feature === 'nullable_policy' && v === 'null' ? { kind: 'null', value: null } : { kind: 'string', value: v })
  const candidatesValid = parsed.length > 0 && parsed.length <= 8 && parsed.every(v => feature === 'credit_limit' ? /^-?\d+$/.test(v) && Number.isSafeInteger(Number(v)) : feature === 'lab_switch' ? v === 'true' || v === 'false' : v.length > 0 && v.length <= 128)
  return <div className={styles.page}>
    <Card title="Remote configuration testing"><div className={styles.form}>
      <p>Controlled typed scalar echo evaluation only. Live Flagsmith SDK, identity, segment and multivariate experiments are unverified. Requested and independently observed values are represented by type and fingerprint; restoration is reported per case.</p>
      <label className={styles.select}>Controlled feature<select name="feature" value={feature} onChange={e => { setFeature(e.target.value); setCandidates(e.target.value === 'credit_limit' ? '2000' : e.target.value === 'lab_switch' ? 'true, false' : e.target.value === 'nullable_policy' ? 'null, relaxed' : 'relaxed') }}><option value="credit_limit">credit_limit · integer</option><option value="policy_label">policy_label · string</option><option value="lab_switch">lab_switch · boolean</option><option value="nullable_policy">nullable_policy · string or null</option></select></label>
      <Input label="Candidate values (comma separated, 1–8)" hint="Booleans use exact true/false; nullable_policy uses null for a typed null. Other entries remain strings." value={candidates} onChange={e => setCandidates(e.target.value)}/>
      <Button disabled={action.busy || !executionEnabled || !candidatesValid} onClick={() => void action.run(s => intelligence('remote-config', { report_id: 'string', cases: 'array', mode: 'string', live_integration: 'string', limitations: 'array' }, { feature, candidates: remoteCandidates }, s))}>Run controlled scalar candidates</Button>
    </div></Card>
    <details><summary>Open recorded remote configuration evidence</summary><Card title="Recorded scalar reports"><ArtifactPicker kind="remote_config" selected={lookup} onSelect={setLookup} disabled={action.busy}/><Input label="Remote configuration report UUID" value={lookup} onChange={event => setLookup(event.target.value.trim())}/><Button disabled={action.busy || !validId(lookup)} onClick={() => void action.run(signal => intelligence(`remote-config/${lookup}`, { report_id: 'string', cases: 'array', mode: 'string', live_integration: 'string', limitations: 'array' }, undefined, signal))}>Open recorded scalar report</Button></Card></details>
    <Feedback busy={action.busy} error={action.error}/>
    {action.result && <ResultRegion label="Remote configuration result" identity={action.result}><Card title="Typed configuration evidence"><ResultSummary result={action.result}/><Evidence value={action.result}/></Card></ResultRegion>}
  </div>
}
