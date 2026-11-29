/* eslint-disable react-refresh/only-export-components -- Shared evidence UI and lifecycle helpers are consumed together; no module side effects. */
import { useEffect, useRef, useState } from 'react'
import { ApiError, isAbortError, MalformedResponseError } from '../../api/client'
import type { Json } from '../../api/intelligence'
import styles from './Intelligence.module.css'

export function useEvidenceAction<T>() {
  const [result, setResult] = useState<T | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [context, setContext] = useState('')
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])
  async function run(operation: (signal: AbortSignal) => Promise<T>, submittedContext = '') {
    active.current?.abort()
    const controller = new AbortController()
    active.current = controller
    setBusy(true); setError(''); setResult(null); setContext(submittedContext)
    try { const value = await operation(controller.signal); if (active.current === controller && !controller.signal.aborted) setResult(value) }
    catch (cause) { if (!isAbortError(cause) && active.current === controller) setError(cause instanceof ApiError ? `Backend reported ${cause.code} (HTTP ${cause.status}). Execution may be disabled or this evidence unavailable.` : cause instanceof MalformedResponseError ? 'The backend returned an unexpected response shape.' : 'Could not reach the backend. No simulated result is shown.') }
    finally { if (active.current === controller) setBusy(false) }
  }
  return { result, busy, error, context, run }
}
export function Evidence({ value, label = 'Recorded evidence' }: { value: Json; label?: string }) {
  return <details className={styles.evidence}><summary>{label}</summary><pre>{JSON.stringify(value, null, 2)}</pre></details>
}
export function Feedback({ busy, error }: { busy: boolean; error: string }) {
  return <>{busy && <p role="status">Request in progress. Controlled execution may take time; an interrupted request does not prove recovery.</p>}{error && <p role="alert">{error}</p>}</>
}
export const validId = (id: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)
export function ids(text: string): string[] { return text.split(/[\s,]+/).filter(Boolean) }
