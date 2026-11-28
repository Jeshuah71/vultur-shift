import { useState, type FormEvent } from 'react'
import { ApiError, NetworkError } from '../../api/client'
import { getTargets, registerTarget } from '../../api/targets'
import { useAsync } from '../../api/useAsync'
import { Button, Card, Dialog, ErrorState, Input, Spinner, Table, type Column } from '../../components/ui'
import type { RegisteredTarget } from '../../types/api'
import styles from './TargetRegistrationPage.module.css'

/**
 * Mirrors backend/app/targets.py's ALLOWED_TARGET_ORIGINS exactly. The
 * backend is the actual enforcement point — this list only avoids letting a
 * user type an origin that is guaranteed to be rejected with 422.
 */
const ALLOWED_TARGET_ORIGINS = ['http://127.0.0.1:8003', 'http://localhost:8003'] as const

const columns: Column<RegisteredTarget>[] = [
  { header: 'ID', render: (row) => <code>{row.id}</code> },
  { header: 'Name', render: (row) => row.registration.name },
  { header: 'Base URL', render: (row) => <code>{row.registration.base_url}</code> },
  { header: 'Reset', render: (row) => <code>{row.registration.reset.method} {row.registration.reset.path}</code> },
  {
    header: 'Observation',
    render: (row) => (
      <code>
        {row.registration.observation.method} {row.registration.observation.path}
      </code>
    ),
  },
]

function describeRegistrationError(error: unknown): string {
  if (error instanceof NetworkError) return 'Could not reach the backend.'
  if (error instanceof ApiError) {
    const messages: Record<string, string> = {
      target_conflict: 'A different target is already registered for this origin.',
      invalid_request: 'The form contains an invalid value (check the base URL and path formats).',
      json_required: 'Request was not sent as JSON.',
      unapproved_origin: 'This browser origin is not approved to register targets.',
    }
    return messages[error.code] ?? `Registration failed: ${error.code}`
  }
  return 'An unexpected error occurred.'
}

interface RegistrationFormProps {
  onRegistered: (target: RegisteredTarget) => void
  onCancel: () => void
}

function RegistrationForm({ onRegistered, onCancel }: RegistrationFormProps) {
  const [name, setName] = useState('')
  const [baseUrl, setBaseUrl] = useState<string>(ALLOWED_TARGET_ORIGINS[0])
  const [resetPath, setResetPath] = useState('/reset')
  const [observationPath, setObservationPath] = useState('/observe')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      const target = await registerTarget({
        name,
        base_url: baseUrl,
        reset: { path: resetPath, method: 'POST' },
        observation: { path: observationPath, method: 'GET' },
      })
      onRegistered(target)
    } catch (caught) {
      setError(describeRegistrationError(caught))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      <Input
        label="Name"
        value={name}
        onChange={(event) => setName(event.target.value)}
        required
        maxLength={100}
      />

      <label>
        <span>Base URL</span>
        <select className={styles.select} value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)}>
          {ALLOWED_TARGET_ORIGINS.map((origin) => (
            <option key={origin} value={origin}>
              {origin}
            </option>
          ))}
        </select>
      </label>

      <Input
        label="Reset path (POST)"
        value={resetPath}
        onChange={(event) => setResetPath(event.target.value)}
        hint="Relative path only, e.g. /reset"
        required
      />

      <Input
        label="Observation path (GET)"
        value={observationPath}
        onChange={(event) => setObservationPath(event.target.value)}
        hint="Relative path only, e.g. /observe"
        required
      />

      {error && <ErrorState message={error} />}

      <div className={styles.actions}>
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={submitting}>
          {submitting ? 'Registering…' : 'Register target'}
        </Button>
      </div>
    </form>
  )
}

/**
 * F03 Target Registration: lists process-local target declarations and lets
 * the user register a new one. This stores a declaration only — the backend
 * performs no availability probe, reset call or Flagsmith authorization
 * here (see docs/API_SPECIFICATION.md's F03 section).
 */
export function TargetRegistrationPage() {
  const targets = useAsync(() => getTargets(), [])
  const [dialogOpen, setDialogOpen] = useState(false)

  return (
    <Card title="Registered targets">
      <div className={styles.toolbar}>
        <Button onClick={() => setDialogOpen(true)}>Register target</Button>
      </div>

      {targets.status === 'loading' && <Spinner label="Loading targets…" />}
      {targets.status === 'error' && <ErrorState message={targets.message} onRetry={targets.reload} />}
      {targets.status === 'success' && targets.data.length === 0 && (
        <p>No targets are registered in this backend process yet. Registration is process-local and clears on restart.</p>
      )}
      {targets.status === 'success' && targets.data.length > 0 && (
        <Table columns={columns} rows={targets.data} rowKey={(row) => row.id} />
      )}

      <Dialog open={dialogOpen} title="Register a target" onClose={() => setDialogOpen(false)}>
        <RegistrationForm
          onRegistered={() => {
            setDialogOpen(false)
            targets.reload()
          }}
          onCancel={() => setDialogOpen(false)}
        />
      </Dialog>
    </Card>
  )
}
