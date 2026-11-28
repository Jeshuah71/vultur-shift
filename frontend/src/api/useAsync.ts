import { useCallback, useEffect, useState } from 'react'
import { ApiError, isAbortError, MalformedResponseError, NetworkError } from './client'

/**
 * Discriminated union modeling every state a request can be in.
 *
 * Using a tagged union (the `status` field) instead of separate
 * `loading`/`error`/`data` booleans means TypeScript can narrow the type:
 * inside `if (state.status === 'success')`, `state.data` is known to exist
 * without an extra null check. This is a common and idiomatic React +
 * TypeScript pattern for request state.
 */
export type AsyncState<T> =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'success'; data: T }

function describeError(error: unknown): string {
  if (error instanceof NetworkError) {
    return 'Could not reach the backend. Is it running on the configured origin?'
  }
  if (error instanceof ApiError) {
    return `Backend reported "${error.code}" (HTTP ${error.status}).`
  }
  if (error instanceof MalformedResponseError) {
    return 'The backend returned an unexpected response shape.'
  }
  return 'An unexpected error occurred.'
}

/**
 * Runs an async fetcher on mount and whenever `deps` changes, tracking
 * loading/success/error state. `deps` mirrors useEffect's dependency array:
 * pass the values the fetcher closes over (e.g. a selected project ID) so a
 * change re-runs the request, the same way a change would re-run an effect.
 *
 * `fetcher` receives an `AbortSignal` that fires when `deps` changes again or
 * the component unmounts, so a superseded request is actually cancelled
 * (not just ignored) — pass it through to `request()`'s own `signal` option
 * for any fetcher that calls the shared API client. Fetchers that don't need
 * cancellation can simply ignore the parameter.
 */
export function useAsync<T>(
  fetcher: (signal: AbortSignal) => Promise<T>,
  deps: React.DependencyList,
): AsyncState<T> & { reload: () => void } {
  // A plain string key lets us compare "did the request identity change?"
  // with a simple !==, including across the reload() counter below.
  const [reloadToken, setReloadToken] = useState(0)
  const key = JSON.stringify([...deps, reloadToken])

  const [state, setState] = useState<AsyncState<T>>({ status: 'loading' })
  const [trackedKey, setTrackedKey] = useState(key)

  // React's documented pattern for "reset state when an input changes":
  // adjust state directly during render instead of in an effect. React
  // detects the state change and re-renders immediately before committing,
  // so the stale 'success'/'error' state from a previous key is never
  // painted. Doing this in an effect instead would need an extra
  // setState('loading') call that lint (react-hooks/set-state-in-effect)
  // flags as a cascading-render risk.
  if (key !== trackedKey) {
    setTrackedKey(key)
    setState({ status: 'loading' })
  }

  useEffect(() => {
    let cancelled = false
    const controller = new AbortController()

    fetcher(controller.signal)
      .then((data) => {
        // Guard against a late response from a previous render's request
        // landing after the component moved on (e.g. the user picked a
        // different project before the first request finished). The abort
        // below usually prevents this outright; this flag is a second,
        // cheaper guard for fetchers that don't fully honor the signal.
        if (!cancelled) setState({ status: 'success', data })
      })
      .catch((error: unknown) => {
        // An aborted request was intentionally superseded, not a failure —
        // either a new request is already in flight (deps changed) or the
        // component unmounted, so there is nothing useful to show.
        if (isAbortError(error)) return
        if (!cancelled) setState({ status: 'error', message: describeError(error) })
      })

    return () => {
      cancelled = true
      controller.abort()
    }
    // key encodes every value in deps plus the reload counter; fetcher
    // itself is expected to be a fresh closure per render, like useEffect's
    // own convention for callback dependencies.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])

  const reload = useCallback(() => setReloadToken((token) => token + 1), [])

  return { ...state, reload }
}
