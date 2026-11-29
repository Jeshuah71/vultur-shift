import { getCapabilities } from '../../api/experiments'
import { Link } from 'react-router-dom'
import { getConnection, getHealth } from '../../api/connection'
import { useAsync } from '../../api/useAsync'
import { modules } from '../../app/modules'
import { Badge, Card, ErrorState, Spinner } from '../../components/ui'
import styles from './OverviewPage.module.css'

function BackendStatusCard() {
  const health = useAsync(() => getHealth(), [])
  const connection = useAsync(() => getConnection(), [])

  return (
    <Card title="Backend status">
      <div className={styles.statusRow}>
        <strong>Process liveness (GET /health):</strong>{' '}
        {health.status === 'loading' && <Spinner label="Checking…" />}
        {health.status === 'error' && <ErrorState message={health.message} onRetry={health.reload} />}
        {health.status === 'success' && <Badge tone="passed">{health.data.status}</Badge>}
      </div>
      <div className={styles.statusRow}>
        <strong>Flagsmith connection (GET /api/connection):</strong>{' '}
        {connection.status === 'loading' && <Spinner label="Checking…" />}
        {connection.status === 'error' && (
          <ErrorState message={connection.message} onRetry={connection.reload} />
        )}
        {connection.status === 'success' && (
          <Badge tone={connection.data.connected ? 'passed' : 'failed'}>{connection.data.code}</Badge>
        )}
      </div>
    </Card>
  )
}

export function OverviewPage() {
  const capability = useAsync(signal => getCapabilities(signal), [])
  return (
    <div>
      <h1>Testing laboratory</h1>
      <p className={styles.intro}>
        Vultur Shift is a Software Transition Testing Laboratory for self-hosted Flagsmith. It
        exercises ordered configuration changes against a real target, not just a single end
        state, so history-dependent defects like <code>BANK-HISTORY-001</code> in the Vultur Bank
        Sandbox become visible.
      </p>

      <Card title="Guided demo">
        <ol>
          <li><Link to="/connection-studio">Inspect connection and target capabilities</Link>. Confirm the disposable scope and available observations.</li>
          <li><Link to="/state-space-explorer">Plan configurations and candidate orders</Link>. Generated paths are untested.</li>
          <li><Link to="/transition-intelligence">Compare matched banking histories</Link>. Select recorded schema-first and engine-first runs with equivalent baselines and workloads.</li>
          <li><Link to="/fault-intelligence">Investigate failures</Link>. Compare evidence, inspect signatures, then explicitly replay or minimize if needed.</li>
          <li><Link to="/safe-path-discovery">Build a release plan</Link>. Review passing edges, conflicts and recovery prerequisites before fresh validation and passive export.</li>
          <li><Link to="/distributed-consistency">Inspect distributed consistency</Link>. Review recorded cache observations and polling limitations.</li>
          <li><Link to="/safety-and-recovery">Inspect safety and restoration evidence</Link>. Execution and recovery have separate outcomes.</li>
          <li><Link to="/developer-ecosystem">Explore CLI, YAML, CI gates and MCP</Link>. Read-only evidence tools do not authorize mutations.</li>
        </ol>
        <p>If a destination has no recorded evidence, do not infer a result. Generate an isolated local demonstration explicitly from the repository root:</p>
        <pre><code>PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.complete_demo</code></pre>
        <p>The command creates a separate temporary laboratory; it does not populate an already running browser laboratory. Open Experiment Lab history to inspect the evidence available to your configured backend. These links never start experiments.</p>
      </Card>

      <div className={styles.grid}>
        <Card title="Evidence before release">
          <p>All 40 catalog features remain targets. Backend acceptance and frontend verification have separate documented scopes. Availability in navigation does not establish live Flagsmith integration or production safety.</p>
          <p>Planning generates possibilities. Recorded experiments establish observations within a controlled context.</p>
        </Card>

        <BackendStatusCard />
        <Card title="Controlled Bank demonstration">
          {capability.status === 'loading' && <Spinner label="Checking lab availability…"/>}
          {capability.status === 'error' && <ErrorState message={capability.message} onRetry={capability.reload}/>}
          {capability.status === 'success' && <Badge tone={capability.data.enabled ? 'passed' : 'warning'}>{capability.data.enabled ? 'Controlled lab available' : 'Execution disabled'}</Badge>}
          <p>Inspect original schema-first and engine-first histories, compare activation orders and check independent business invariants. No run starts by following these links.</p>
          <p><Link to="/experiment-runner">Browse Bank evidence</Link> · <Link to="/transition-intelligence">Compare histories</Link> · <Link to="/safety-and-recovery">Inspect recovery</Link></p>
        </Card>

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
