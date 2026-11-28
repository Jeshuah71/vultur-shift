import { X } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { getFeatures } from '../../../api/discovery'
import { useAsync } from '../../../api/useAsync'
import { Button, ErrorState, Input, Spinner } from '../../../components/ui'
import { MAX_FLAGS } from '../../../types/stateSpace'
import { MAX_BROWSER_FLAG_ID } from '../../../types/planning'
import type { FlagRef } from '../flagRef'
import styles from './FeatureFlagSelector.module.css'

interface FeatureFlagSelectorProps {
  selected: FlagRef[]
  onChange: (flags: FlagRef[]) => void
}

/**
 * F05's BooleanStateSpace treats every selected flag as a plain positive
 * integer id with no notion of "this one is boolean-typed" — in Flagsmith,
 * every feature already has a boolean enabled/disabled state regardless of
 * its remote-config value_type, so any discovered feature is a valid F05
 * input. This component lists real features from GET /api/features (the F02
 * Environment Explorer route) and lets the user pick up to MAX_FLAGS of them.
 *
 * Falling back to manual entry (typing an id/label pair) keeps this page
 * usable per requirement #17 even when Flagsmith credentials are missing or
 * the backend is unreachable — the rest of the State Space Explorer only
 * needs numeric ids, never a live Flagsmith read.
 */
function DiscoveredFeatureList({
  projectId,
  environmentId,
  selected,
  onToggle,
}: {
  projectId: number
  environmentId: number
  selected: FlagRef[]
  onToggle: (flag: FlagRef) => void
}) {
  const features = useAsync(() => getFeatures(projectId, environmentId), [projectId, environmentId])

  if (features.status === 'loading') return <Spinner label="Loading features…" />
  if (features.status === 'error') {
    return <ErrorState message={features.message} onRetry={features.reload} />
  }
  if (features.data.results.length === 0) return <p>This environment has no features.</p>

  const selectedIds = new Set(selected.map((flag) => flag.id))
  const atLimit = selected.length >= MAX_FLAGS

  return (
    <div className={styles.list}>
      {features.data.results.map((feature) => {
        const isSelected = selectedIds.has(feature.id)
        const disabled = !isSelected && atLimit
        return (
          <label key={feature.id} className={`${styles.row} ${disabled ? styles.rowDisabled : ''}`}>
            <input
              type="checkbox"
              checked={isSelected}
              disabled={disabled}
              onChange={() =>
                onToggle({ id: feature.id, name: feature.name, source: 'discovered' })
              }
            />
            <span className={styles.flagName}>{feature.name}</span>
            <span className={styles.flagId}>#{feature.id}</span>
          </label>
        )
      })}
    </div>
  )
}

export function FeatureFlagSelector({ selected, onChange }: FeatureFlagSelectorProps) {
  const [projectId, setProjectId] = useState('')
  const [environmentId, setEnvironmentId] = useState('')
  const [appliedScope, setAppliedScope] = useState<{ projectId: number; environmentId: number } | null>(
    null,
  )

  const [manualId, setManualId] = useState('')
  const [manualName, setManualName] = useState('')
  const [manualError, setManualError] = useState<string | null>(null)

  function handleLoadFeatures(event: FormEvent) {
    event.preventDefault()
    const parsedProject = Number(projectId)
    const parsedEnvironment = Number(environmentId)
    if (parsedProject > 0 && parsedEnvironment > 0) {
      setAppliedScope({ projectId: parsedProject, environmentId: parsedEnvironment })
    }
  }

  function toggleFlag(flag: FlagRef) {
    const exists = selected.some((existing) => existing.id === flag.id)
    if (exists) {
      onChange(selected.filter((existing) => existing.id !== flag.id))
      return
    }
    if (selected.length >= MAX_FLAGS) return
    onChange([...selected, flag])
  }

  function handleAddManual(event: FormEvent) {
    event.preventDefault()
    setManualError(null)

    const id = Number(manualId)
    if (!Number.isInteger(id) || id <= 0) {
      setManualError('Flag id must be a positive integer.')
      return
    }
    // Matches backend/app/planning_router.py's MAX_BROWSER_FLAG_ID exactly:
    // beyond this, a JS number can't represent the id precisely, and the
    // live planning endpoints reject it. Catching it here gives a specific
    // message instead of a round trip ending in a generic 422.
    if (id > MAX_BROWSER_FLAG_ID) {
      setManualError(`Flag id must not exceed ${MAX_BROWSER_FLAG_ID}.`)
      return
    }
    if (selected.some((flag) => flag.id === id)) {
      setManualError('This flag id is already selected.')
      return
    }
    if (selected.length >= MAX_FLAGS) {
      setManualError(`Cannot select more than ${MAX_FLAGS} flags.`)
      return
    }

    onChange([...selected, { id, name: manualName.trim() || `flag ${id}`, source: 'manual' }])
    setManualId('')
    setManualName('')
  }

  const caseCount = 2 ** selected.length

  return (
    <div>
      <form className={styles.form} onSubmit={handleLoadFeatures}>
        <Input
          label="Project ID"
          type="number"
          min={1}
          value={projectId}
          onChange={(event) => setProjectId(event.target.value)}
        />
        <Input
          label="Environment ID"
          type="number"
          min={1}
          value={environmentId}
          onChange={(event) => setEnvironmentId(event.target.value)}
        />
        <Button type="submit" variant="secondary">
          Load features
        </Button>
      </form>

      {appliedScope && (
        <DiscoveredFeatureList
          projectId={appliedScope.projectId}
          environmentId={appliedScope.environmentId}
          selected={selected}
          onToggle={toggleFlag}
        />
      )}

      <form className={styles.manualForm} onSubmit={handleAddManual} noValidate>
        <Input
          label="Manual flag id"
          type="number"
          min={1}
          value={manualId}
          onChange={(event) => setManualId(event.target.value)}
          hint="Use when Flagsmith discovery is unavailable"
        />
        <Input
          label="Label (optional)"
          value={manualName}
          onChange={(event) => setManualName(event.target.value)}
        />
        <Button type="submit" variant="secondary">
          Add
        </Button>
      </form>
      {manualError && <ErrorState message={manualError} />}

      <div className={styles.summary}>
        <strong>
          {selected.length}/{MAX_FLAGS} flags selected
        </strong>
        <span>
          2<sup>{selected.length}</sup> = {caseCount} possible configurations
        </span>
      </div>

      {selected.length > 0 && (
        <div className={styles.selectedChips}>
          {selected.map((flag) => (
            <span key={flag.id} className={styles.chip}>
              {flag.name} (#{flag.id})
              <button
                type="button"
                className={styles.chipRemove}
                onClick={() => onChange(selected.filter((existing) => existing.id !== flag.id))}
                aria-label={`Remove ${flag.name}`}
              >
                <X size={12} aria-hidden="true" />
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
