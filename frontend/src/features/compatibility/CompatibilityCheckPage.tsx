import { useState, type FormEvent } from 'react'
import { ApiError, NetworkError } from '../../api/client'
import { getCompatibility } from '../../api/compatibility'
import { getTargets } from '../../api/targets'
import { useAsync } from '../../api/useAsync'
import { Badge, Button, type BadgeTone, Card, ErrorState, Input, Spinner, Table, type Column } from '../../components/ui'
import type { CapabilityResult, CompatibilityReport } from '../../types/api'
import styles from './CompatibilityCheckPage.module.css'

const statusTone: Record<CapabilityResult['status'], BadgeTone> = {
  verified: 'passed',
  failed: 'failed',
  unsupported: 'warning',
  untested: 'untested',
}

const readStatusTone: Record<CompatibilityReport['read_status'], BadgeTone> = {
  verified: 'passed',
  partial: 'warning',
  failed: 'failed',
  untested: 'untested',
}

const columns: Column<CapabilityResult>[] = [
  { header: 'Capability', render: (row) => row.capability },
  { header: 'Status', render: (row) => <Badge tone={statusTone[row.status]}>{row.status}</Badge> },
  { header: 'Reason', render: (row) => <code>{row.reason}</code> },
]

function describeCompatibilityError(error: unknown): string {
  if (error instanceof NetworkError) return 'Could not reach the backend.'
  if (error instanceof ApiError) {
    if (error.status === 422) return 'Project ID, environment ID or target ID is invalid.'
    if (error.status === 503) return `Backend reported "${error.code}".`
    return `Request failed: ${error.code}`
  }
  return 'An unexpected error occurred.'
}

/**
 * F04 Compatibility Check: a scoped, read-only diagnostic. HTTP 200 here
 * means the diagnostic completed, not that writes or target execution are
 * supported — docs/API_SPECIFICATION.md is explicit that configuration_write,
 * target_observation and target_reset stay untested unless a target probe
 * is actually implemented, which it is not yet.
 */
export function CompatibilityCheckPage() {
  const targets = useAsync(() => getTargets(), [])

  const [projectId, setProjectId] = useState('')
  const [environmentId, setEnvironmentId] = useState('')
  const [targetId, setTargetId] = useState('')
  const [report, setReport] = useState<CompatibilityReport | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setLoading(true)
    setError(null)
    setReport(null)
    try {
      const result = await getCompatibility(
        Number(projectId),
        Number(environmentId),
        targetId === '' ? undefined : targetId,
      )
      setReport(result)
    } catch (caught) {
      setError(describeCompatibilityError(caught))
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card title="Compatibility Check">
      <form className={styles.form} onSubmit={handleSubmit}>
        <Input
          label="Project ID"
          type="number"
          min={1}
          value={projectId}
          onChange={(event) => setProjectId(event.target.value)}
          required
        />
        <Input
          label="Environment ID"
          type="number"
          min={1}
          value={environmentId}
          onChange={(event) => setEnvironmentId(event.target.value)}
          required
        />
        <div className={styles.field}>
          <label className={styles.label} htmlFor="target-select">
            Target (optional)
          </label>
          <select
            id="target-select"
            className={styles.select}
            value={targetId}
            onChange={(event) => setTargetId(event.target.value)}
          >
            <option value="">None</option>
            {targets.status === 'success' &&
              targets.data.map((target) => (
                <option key={target.id} value={target.id}>
                  {target.registration.name}
                </option>
              ))}
          </select>
        </div>
        <Button type="submit" disabled={loading}>
          {loading ? 'Checking…' : 'Run check'}
        </Button>
      </form>

      {loading && <Spinner label="Running compatibility diagnostic…" />}
      {error && <ErrorState message={error} />}

      {report && (
        <div>
          <div className={styles.summaryRow}>
            <p>
              <strong>Scope:</strong> <code>{report.scope}</code>
            </p>
            <p>
              <strong>Read status:</strong> <Badge tone={readStatusTone[report.read_status]}>{report.read_status}</Badge>
            </p>
            <p>
              <strong>Version:</strong> <Badge tone="untested">{report.version.status}</Badge>{' '}
              <small>{report.version.reason}</small>
            </p>
          </div>
          <Table columns={columns} rows={report.capabilities} rowKey={(row) => row.capability} />
        </div>
      )}
    </Card>
  )
}
