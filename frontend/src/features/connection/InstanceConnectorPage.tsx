import { getConnection, getHealth } from '../../api/connection'
import { useAsync } from '../../api/useAsync'
import { Badge, Button, Card, ErrorState, Spinner } from '../../components/ui'

/**
 * F01 Instance Connector: reports whether the backend process is up and
 * whether it can reach the configured Flagsmith instance, using the two
 * real routes in backend/app/main.py. It never receives or displays a
 * management key — GET /api/connection's own response contract excludes
 * credentials (see Settings in backend/app/config.py and ConnectionResult
 * in backend/app/integrations/flagsmith.py).
 */
export function InstanceConnectorPage() {
  const health = useAsync(() => getHealth(), [])
  const connection = useAsync(() => getConnection(), [])

  return (
    <Card title="Instance Connector">
      <section>
        <h4>Process liveness</h4>
        {health.status === 'loading' && <Spinner label="Checking GET /health…" />}
        {health.status === 'error' && <ErrorState message={health.message} onRetry={health.reload} />}
        {health.status === 'success' && (
          <p>
            <Badge tone="passed">{health.data.status}</Badge> Backend process is running. This does
            not indicate Flagsmith connectivity.
          </p>
        )}
      </section>

      <section style={{ marginTop: '1.5rem' }}>
        <h4>Flagsmith connection</h4>
        {connection.status === 'loading' && <Spinner label="Checking GET /api/connection…" />}
        {connection.status === 'error' && (
          <ErrorState message={connection.message} onRetry={connection.reload} />
        )}
        {connection.status === 'success' && (
          <p>
            <Badge tone={connection.data.connected ? 'passed' : 'failed'}>
              {connection.data.connected ? 'Connected' : 'Not connected'}
            </Badge>{' '}
            Diagnostic code: <code>{connection.data.code}</code>
          </p>
        )}
        <Button variant="secondary" onClick={connection.reload} disabled={connection.status === 'loading'}>
          Re-check connection
        </Button>
      </section>
    </Card>
  )
}
