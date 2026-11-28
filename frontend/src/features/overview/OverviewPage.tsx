import { Link } from 'react-router-dom'
import { getConnection, getHealth } from '../../api/connection'
import { useAsync } from '../../api/useAsync'
import { modules } from '../../app/modules'
import { Badge, Card, ErrorState, Spinner } from '../../components/ui'
import styles from './OverviewPage.module.css'

/**
 * The accepted-feature count below is a fixed number copied from
 * docs/FEATURE_STATUS.md, not a value computed from live data — this
 * project's rules forbid fabricating metrics, and the frontend has no route
 * that reports catalog acceptance. Update this literal by hand only when
 * FEATURE_STATUS.md changes, and say where it comes from.
 */
const ACCEPTED_FEATURE_COUNT = 15
const TOTAL_FEATURE_COUNT = 40

function BackendStatusCard() {
  const health = useAsync(() => getHealth(), [])
  const connection = useAsync(() => getConnection(), [])

  return (
    <Card title="Backend status">
      <p>
        <strong>Process liveness (GET /health):</strong>{' '}
        {health.status === 'loading' && <Spinner label="Checking…" />}
        {health.status === 'error' && <ErrorState message={health.message} onRetry={health.reload} />}
        {health.status === 'success' && <Badge tone="passed">{health.data.status}</Badge>}
      </p>
      <p>
        <strong>Flagsmith connection (GET /api/connection):</strong>{' '}
        {connection.status === 'loading' && <Spinner label="Checking…" />}
        {connection.status === 'error' && (
          <ErrorState message={connection.message} onRetry={connection.reload} />
        )}
        {connection.status === 'success' && (
          <Badge tone={connection.data.connected ? 'passed' : 'failed'}>{connection.data.code}</Badge>
        )}
      </p>
    </Card>
  )
}

export function OverviewPage() {
  return (
    <div>
      <p className={styles.intro}>
        Vultur Shift is a Software Transition Testing Laboratory for self-hosted Flagsmith. It
        exercises ordered configuration changes against a real target, not just a single end
        state, so history-dependent defects like <code>BANK-HISTORY-001</code> in the Vultur Bank
        Sandbox become visible.
      </p>

      <div className={styles.grid}>
        <Card title="Feature catalog">
          <div className={styles.metric}>
            {ACCEPTED_FEATURE_COUNT}/{TOTAL_FEATURE_COUNT}
          </div>
          <div className={styles.metricLabel}>
            Accepted features, per <code>docs/FEATURE_STATUS.md</code>
          </div>
        </Card>

        <BackendStatusCard />

        <Card title="Available modules">
          <ul>
            {modules
              .filter((mod) => mod.available && mod.path !== '/')
              .map((mod) => (
                <li key={mod.id}>
                  <Link to={mod.path}>{mod.label}</Link>
                </li>
              ))}
          </ul>
        </Card>
      </div>
    </div>
  )
}
