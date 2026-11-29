import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError, isAbortError, MalformedResponseError, NetworkError } from '../../api/client'
import { consistencyAvailable, listConsistency, runConsistency, type ConsistencyFeature, type ConsistencyReport, type ConsistencyRequest, type EffectiveConfiguration, type InstanceReading } from '../../api/consistency'
import { useAsync } from '../../api/useAsync'
import { Button, Card, EmptyState, ErrorState, Input } from '../../components/ui'
import { Help, Identifier, ResultRegion, WorkspaceTabs } from '../../components/workspace/Workspace'
import styles from './DistributedConsistencyPage.module.css'

const ms = (value: number | null) => value === null ? 'Not observed' : `${value.toFixed(3)} ms`
const values = (configuration: EffectiveConfiguration[]) => configuration.length ? configuration.map(c => `feature ${c.feature_id} / state ${c.feature_state_id}: ${c.value.kind} ${JSON.stringify(c.value.value)}`).join('; ') : 'No usable values'
const statusColor: Record<InstanceReading['status'], string> = { converged: 'var(--color-passed)', stale: 'var(--color-warning)', unavailable: 'var(--color-untested)', inconsistent: 'var(--color-failed)', late: 'var(--color-secondary)' }

export function ConsistencyEvidence({ report }: { report: ConsistencyReport }) {
  const r = report.evidence
  const maxTime = Math.max(r.request.timeout_ms, ...r.timeline.flatMap(f => f.readings.map(x => x.after_ack_ms)), 1)
  return <div className={styles.stack}>
    <Card title="Recorded consistency result">
      <Identifier value={report.id} label="consistency report ID"/>
      <dl className={styles.metrics}>
        <div><dt>Outcome</dt><dd>{r.outcome}</dd></div><div><dt>Stop reason</dt><dd>{r.stop_reason}</dd></div>
        <div><dt>Control acknowledgement</dt><dd>{r.acknowledgement} · {ms(r.mutation_ack_elapsed_ms)}</dd></div>
        <div><dt>Independent control verification</dt><dd>{r.control_outcome} · {r.control_code}</dd></div>
        <div><dt>Configuration restoration</dt><dd>{r.recovery}</dd></div><div><dt>Polling resolution / budget</dt><dd>{r.request.poll_ms} ms / {r.request.max_polls} rounds</dd></div>
      </dl>
      <p><strong>Baseline:</strong> {values(r.baseline)}</p><p><strong>Expected:</strong> {values(r.expected)}</p>
      <details><summary>Evidence identity</summary><p className={styles.identity}>Mutation experiment: {report.mutationId}<br />Target: {r.target_id}<br />Scope: {r.scope_fingerprint}<br />Context: {r.context}</p></details>
    </Card>
    <Card title="Propagation by application instance">
      <div className={styles.scroll}><table className={styles.table}><thead><tr><th>Instance / cache TTL</th><th>First expected observation</th><th>Stale reads</th><th>Unavailable / late</th><th>Observation limit</th></tr></thead><tbody>
        {r.propagation.map(p => <tr key={p.instance_id}><th scope="row">{p.name} / {p.ttl_ms} ms</th><td>{ms(p.first_expected_ms)}</td><td>{p.stale_reads}</td><td>{p.unavailable_reads} / {p.late_reads}</td><td>{p.censored ? 'Censored — expected value not observed within budget' : 'Observed within budget'}</td></tr>)}
      </tbody></table></div>
      <Help label="Censored observations">Censored means the expected value was not observed within the measurement budget. It does not mean convergence never occurs. Stale counts and windows describe actual sampled readings, not continuous observation.</Help><p>Latency starts at acknowledged control update. Cache priming precedes acknowledgement. Missing or late observations never establish timely convergence.</p>
    </Card>
    <Card title="Convergence timeline">
      {r.timeline.length === 0 ? <EmptyState title="No application observation frames recorded" /> : <>
        <svg role="img" aria-label={`Observed instance readings from 0 to ${maxTime.toFixed(1)} milliseconds after acknowledgement. Detailed values follow below.`} viewBox={`0 0 800 ${70 + r.propagation.length * 55}`} className={styles.chart}>
          <text x="160" y="20">0 ms after acknowledgement</text><text x="650" y="20">{maxTime.toFixed(1)} ms</text>
          {r.propagation.map((p, i) => <g key={p.instance_id}><text x="5" y={57 + i * 55}>{p.name}</text><line x1="160" x2="780" y1={52 + i * 55} y2={52 + i * 55} stroke="var(--color-border-strong)" />
            {r.timeline.flatMap((f, fi) => f.readings.filter(x => x.instance_id === p.instance_id).map(x => <circle key={fi} cx={160 + 620 * x.after_ack_ms / maxTime} cy={52 + i * 55} r="5" fill={statusColor[x.status]}><title>{p.name}: {x.status} at {ms(x.after_ack_ms)}; cache {x.cache_hit === null ? 'unknown' : x.cache_hit ? 'hit' : 'miss'}; {values(x.configuration)}</title></circle>))}
          </g>)}
        </svg>
        <p className={styles.legend}>{Object.entries(statusColor).map(([name, color]) => <span key={name}><span style={{ background: color }} />{name}</span>)}</p>
        <p>Frames sample instances sequentially. Agreement is observational; equal stale values do not mean expected convergence.</p>
        <div className={styles.scroll}><table className={styles.table}><caption>Actual readings and instance-specific drift</caption><thead><tr><th>Frame / agreement</th><th>Instance / read time</th><th>Status</th><th>Cache</th><th>Typed effective values</th><th>Differing features</th></tr></thead><tbody>
          {r.timeline.flatMap((f, i) => f.readings.map(x => <tr key={`${i}-${x.instance_id}`}><td>{ms(f.after_ack_ms)} / {f.agreement}</td><td>{x.name} / {ms(x.after_ack_ms)}</td><td>{x.status}</td><td>{x.cache_hit === null ? 'Unknown' : x.cache_hit ? 'Hit' : 'Miss'}</td><td>{values(x.configuration)}</td><td>{x.differing_feature_ids.join(', ') || 'None recorded'}</td></tr>))}
        </tbody></table></div>
      </>}
    </Card>
    <Card title="Observed consistency windows">
      {r.windows.length === 0 ? <p>No inter-instance divergence window recorded. This does not prove absence of divergence between samples.</p> : <div className={styles.scroll}><table className={styles.table}><thead><tr><th>First / last divergent observation</th><th>First later agreement</th><th>First expected convergence</th><th>End state</th><th>Limitations</th></tr></thead><tbody>{r.windows.map((w, i) => <tr key={i}><td>{ms(w.first_divergent_ms)} / {ms(w.last_divergent_ms)}</td><td>{ms(w.first_later_agreement_ms)}</td><td>{ms(w.first_later_converged_ms)}</td><td>{w.ended_in ?? 'Not observed'}</td><td>{w.censored ? 'Censored / open interval' : 'Closed observed interval'}{w.incomplete_observations ? '; incomplete observations' : ''}</td></tr>)}</tbody></table></div>}
    </Card>
    <Card title="Interpretation and limitations"><p>Controlled local measurements using actual TTL caches in in-process ASGI instances. Live Flagsmith SDK integration: <strong>{r.live_flagsmith_sdk}</strong>. Configuration restoration does not establish application cache reset.</p><ul>{r.limitations.map((text, i) => <li key={i}>{text}</li>)}</ul></Card>
  </div>
}

function actionError(error: unknown): string {
  if (error instanceof ApiError) return `Backend reported ${error.code} (HTTP ${error.status}). Execution is not retried. Inspect history and recovery evidence before another run.`
  if (error instanceof MalformedResponseError) return 'The backend returned an unexpected response shape. The execution outcome is uncertain; inspect history before another run.'
  if (error instanceof NetworkError) return 'Could not reach the backend. If execution was submitted, its outcome is uncertain; inspect history before another run.'
  return 'The request could not be completed. No automatic retry was attempted.'
}

export function DistributedConsistencyPage() {
  const [tab, setTab] = useState('history')
  const [after, setAfter] = useState<string | undefined>()
  const history = useAsync(signal => listConsistency(after, signal), [after])
  const capability = useAsync(signal => consistencyAvailable(signal), [])
  const [selected, setSelected] = useState<ConsistencyReport | null>(null)
  const [feature, setFeature] = useState<ConsistencyFeature>('credit_limit')
  const [timeout, setTimeoutMs] = useState(500)
  const [poll, setPoll] = useState(10)
  const [rounds, setRounds] = useState(64)
  const [policies, setPolicies] = useState([{ name: 'uncached', ttl_ms: 0 }, { name: 'cached', ttl_ms: 80 }])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const running = useRef<AbortController | null>(null)
  useEffect(() => () => { running.current?.abort(); running.current = null }, [])
  const valid = Number.isInteger(timeout) && timeout >= 20 && timeout <= 2000 && Number.isInteger(poll) && poll >= 5 && poll <= 100 && poll <= timeout && Number.isInteger(rounds) && rounds >= 2 && rounds <= 64 && policies.every(p => /^[a-z][a-z0-9-]{0,31}$/.test(p.name) && Number.isInteger(p.ttl_ms) && p.ttl_ms >= 0 && p.ttl_ms <= 1000) && new Set(policies.map(p => p.name)).size === policies.length
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (running.current || !valid || capability.status !== 'success' || !capability.data) return
    const controller = new AbortController(); running.current = controller
    setBusy(true); setError(null)
    const body: ConsistencyRequest = { feature, timeout_ms: timeout, poll_ms: poll, max_polls: rounds, instances: policies }
    try {
      const result = await runConsistency(body, controller.signal)
      if (running.current === controller && !controller.signal.aborted) { setSelected(result); setTab('analysis'); history.reload() }
    } catch (cause: unknown) { if (running.current === controller && !controller.signal.aborted && !isAbortError(cause)) setError(actionError(cause)) }
    finally { if (running.current === controller) { running.current = null; setBusy(false) } }
  }
  return <div className={styles.page}>
    <header><h1>Distributed Consistency</h1><p>Measure propagation, instance drift and cache behavior using controlled local observations. These are not live Flagsmith SDK benchmarks.</p></header>
    {busy && tab !== 'configuration' && <p role="status">A controlled measurement is pending. Leaving its configuration view does not cancel or establish recovery.</p>}{error && tab !== 'configuration' && <ErrorState message={error}/>}
    <WorkspaceTabs label="Consistency workflows" value={tab} onChange={setTab} tabs={[
      { id: 'history', label: 'History', content: <div>    <Card title="Recorded consistency experiments">
      <Button variant="secondary" onClick={history.reload}>Refresh history</Button>
      {history.status === 'loading' && <p role="status">Loading recorded evidence…</p>}
      {history.status === 'error' && <ErrorState message={history.message} onRetry={history.reload} />}
      {history.status === 'success' && <>
        {history.data.records.length === 0 ? <EmptyState title="No consistency evidence on this page"><p>Run an explicitly initiated controlled measurement after enabling the lab, or return to the first history page.</p></EmptyState> : <ul className={styles.history}>{history.data.records.map(r => <li key={r.id}><Button variant="ghost" aria-pressed={selected?.id === r.id} onClick={() => { setSelected({ ...r }); setTab('analysis') }}>{r.evidence.request.feature} · {r.evidence.outcome} · {r.id.slice(0, 8)}</Button><Identifier value={r.id} label="consistency report ID"/></li>)}</ul>}
        <div className={styles.actions}><Button variant="secondary" disabled={after === undefined} onClick={() => setAfter(undefined)}>First page</Button><Button variant="secondary" disabled={!history.data.nextAfter} onClick={() => setAfter(history.data.nextAfter ?? undefined)}>Next page</Button></div>
      </>}
    </Card>
</div> },
      { id: 'configuration', label: 'Measurement configuration', content: <div>    <Card title="Controlled cache experiment">
      <p>Execution uses server-owned typed fixtures, independent application instances and bounded polling. It changes a disposable local configuration and attempts verified restoration. No experiment runs automatically.</p>
      {capability.status === 'loading' && <p role="status">Checking controlled execution availability…</p>}
      {capability.status === 'error' && <ErrorState message={capability.message} onRetry={capability.reload} />}
      {capability.status === 'success' && !capability.data && <EmptyState title="Controlled execution is disabled"><p>An operator must start the opt-in controlled lab. Historical evidence remains available when configured.</p></EmptyState>}
      <form onSubmit={submit} className={styles.stack}>
        <fieldset disabled={busy}><legend>Bounded measurement settings</legend><div className={styles.formGrid}>
          <label className={styles.field}>Typed fixture<select name="feature" value={feature} onChange={e => setFeature(e.target.value as ConsistencyFeature)}><option value="credit_limit">credit_limit · integer 1000 → 2000</option><option value="policy_label">policy_label · string strict → relaxed</option><option value="lab_switch">lab_switch · boolean false → true</option></select></label>
          <Input label="Timeout (ms)" type="number" min={20} max={2000} value={timeout} onChange={e => setTimeoutMs(e.target.valueAsNumber)} />
          <Input label="Poll interval (ms)" type="number" min={5} max={100} value={poll} onChange={e => setPoll(e.target.valueAsNumber)} />
          <Input label="Maximum polling rounds" type="number" min={2} max={64} value={rounds} onChange={e => setRounds(e.target.valueAsNumber)} />
        </div></fieldset>
        <fieldset disabled={busy}><legend>Application instances (2–4)</legend>{policies.map((p, i) => <div key={i} className={styles.instance}>
          <Input label={`Instance ${i + 1} name`} value={p.name} onChange={e => setPolicies(old => old.map((v, n) => n === i ? { ...v, name: e.target.value } : v))} />
          <Input label={`Instance ${i + 1} cache TTL (ms)`} type="number" min={0} max={1000} value={p.ttl_ms} onChange={e => setPolicies(old => old.map((v, n) => n === i ? { ...v, ttl_ms: e.target.valueAsNumber } : v))} />
          {policies.length > 2 && <Button type="button" variant="ghost" onClick={() => setPolicies(old => old.filter((_, n) => n !== i))}>Remove instance {i + 1}</Button>}
        </div>)}<Button type="button" variant="secondary" disabled={policies.length >= 4} onClick={() => setPolicies(old => [...old, { name: `cached-${old.length + 1}`, ttl_ms: 160 }])}>Add instance</Button></fieldset>
        {!valid && <p role="alert">Use unique lowercase instance names, integer values within bounds, and a poll interval no greater than timeout.</p>}
        <div><Button type="submit" disabled={busy || !valid || capability.status !== 'success' || !capability.data}>{busy ? 'Measuring and restoring…' : 'Run controlled measurement'}</Button></div>
      </form>
      {busy && <p role="status">Waiting for measured evidence and recovery. Leaving this page does not establish that execution stopped.</p>}
      {error && <ErrorState message={error} />}
    </Card>
</div> },
      { id: 'analysis', label: 'Propagation, drift & cache', content: <div>    {selected ? <ResultRegion label="Selected consistency analysis" identity={selected}><ConsistencyEvidence report={selected}/></ResultRegion> : <EmptyState title="Select a recorded experiment to inspect its measured evidence" />}</div> },
    ]}/>
  </div>
}
export default DistributedConsistencyPage
