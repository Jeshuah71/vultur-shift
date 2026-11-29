import { useEffect, useRef, useState } from 'react'
import { ApiError, isAbortError } from '../../api/client'
function errorMessage(error: unknown): string { return error instanceof ApiError ? `Backend reported ${error.code} (HTTP ${error.status}).` : 'Evidence unavailable. Check the backend connection; no simulated results were substituted.' }
export function useExperimentAction() {
  const ref = useRef<AbortController | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => () => ref.current?.abort(), [])
  async function execute<T>(task: (signal: AbortSignal) => Promise<T>, receive: (value: T) => void) {
    ref.current?.abort()
    const controller = new AbortController(); ref.current = controller
    setBusy(true); setError('')
    try { const result = await task(controller.signal); if (!controller.signal.aborted) receive(result) }
    catch (e) { if (!controller.signal.aborted && !isAbortError(e)) setError(errorMessage(e)) }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }
  return { busy, error, execute }
}
