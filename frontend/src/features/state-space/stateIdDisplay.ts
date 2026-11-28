/**
 * Shortens a state id for display without altering the canonical id used for
 * lookups/keys/equality anywhere else. Preview ids are already short and
 * human-readable (see preview/stateGeneration.ts); real backend ids are a
 * full "state-v1-<64 hex chars>" SHA-256 fingerprint (backend/app/
 * state_generator.py) that would overflow a graph node or table cell
 * unshortened. Truncating to a prefix (not re-hashing or reformatting) keeps
 * this a display-only concern — the full id is still what's stored, compared
 * and sent back if this page ever needs to reference a specific state.
 */
export function shortStateId(stateId: string): string {
  const previewPrefix = 'preview-state-'
  if (stateId.startsWith(previewPrefix)) return stateId.slice(previewPrefix.length)

  const backendPrefix = 'state-v1-'
  if (stateId.startsWith(backendPrefix)) {
    const hash = stateId.slice(backendPrefix.length)
    return `${backendPrefix}${hash.slice(0, 8)}…`
  }

  return stateId
}
