import { useState } from 'react'
import { getEnvironments, getFeatures, getProjects } from '../../api/discovery'
import { useAsync } from '../../api/useAsync'
import { Badge, Card, ErrorState, Pagination, Spinner, Table, type Column } from '../../components/ui'
import type { EnvironmentSummary, FeatureSummary, ProjectSummary } from '../../types/api'
import styles from './EnvironmentExplorerPage.module.css'

/**
 * F02 Environment Explorer drills down Project -> Environment -> Feature
 * states, each level only fetched once its parent is selected. Splitting
 * each level into its own small component (rather than one big component
 * with null-guarded fetch calls) means useAsync only starts a request once
 * that component actually mounts, i.e. once the user has made a selection.
 */

const projectColumns: Column<ProjectSummary>[] = [
  { header: 'ID', render: (row) => row.id },
  { header: 'Name', render: (row) => row.name },
  { header: 'Organisation', render: (row) => row.organisation },
]

function ProjectsSection({
  selectedId,
  onSelect,
}: {
  selectedId: number | null
  onSelect: (id: number) => void
}) {
  const projects = useAsync(() => getProjects(), [])

  if (projects.status === 'loading') return <Spinner label="Loading projects…" />
  if (projects.status === 'error') return <ErrorState message={projects.message} onRetry={projects.reload} />
  if (projects.data.length === 0) return <p>No projects were returned by the connected Flagsmith instance.</p>

  return (
    <Table
      columns={[
        ...projectColumns,
        {
          header: 'Select',
          render: (row) => (
            <button
              type="button"
              className={styles.rowButton}
              onClick={() => onSelect(row.id)}
              aria-pressed={selectedId === row.id}
            >
              {selectedId === row.id ? 'Selected' : 'View environments'}
            </button>
          ),
        },
      ]}
      rows={projects.data}
      rowKey={(row) => row.id}
    />
  )
}

const environmentColumns: Column<EnvironmentSummary>[] = [
  { header: 'ID', render: (row) => row.id },
  { header: 'Name', render: (row) => row.name },
]

function EnvironmentsSection({
  projectId,
  selectedId,
  onSelect,
}: {
  projectId: number
  selectedId: number | null
  onSelect: (id: number) => void
}) {
  const [page, setPage] = useState(1)
  const environments = useAsync(() => getEnvironments(projectId, page), [projectId, page])

  if (environments.status === 'loading') return <Spinner label="Loading environments…" />
  if (environments.status === 'error') {
    return <ErrorState message={environments.message} onRetry={environments.reload} />
  }
  if (environments.data.results.length === 0) return <p>This project has no environments.</p>

  return (
    <>
      <Table
        columns={[
          ...environmentColumns,
          {
            header: 'Select',
            render: (row) => (
              <button
                type="button"
                className={styles.rowButton}
                onClick={() => onSelect(row.id)}
                aria-pressed={selectedId === row.id}
              >
                {selectedId === row.id ? 'Selected' : 'View features'}
              </button>
            ),
          },
        ]}
        rows={environments.data.results}
        rowKey={(row) => row.id}
      />
      <Pagination
        page={environments.data.page}
        hasNext={environments.data.has_next}
        count={environments.data.count}
        onPageChange={setPage}
      />
    </>
  )
}

const featureColumns: Column<FeatureSummary>[] = [
  { header: 'ID', render: (row) => row.id },
  { header: 'Name', render: (row) => row.name },
  {
    header: 'State',
    render: (row) =>
      !row.state_available ? (
        <Badge tone="untested">Unavailable</Badge>
      ) : row.enabled ? (
        <Badge tone="passed">Enabled</Badge>
      ) : (
        <Badge tone="neutral">Disabled</Badge>
      ),
  },
  { header: 'Value type', render: (row) => row.value_type ?? '—' },
]

function FeaturesSection({ projectId, environmentId }: { projectId: number; environmentId: number }) {
  const [page, setPage] = useState(1)
  const features = useAsync(() => getFeatures(projectId, environmentId, page), [projectId, environmentId, page])

  if (features.status === 'loading') return <Spinner label="Loading feature states…" />
  if (features.status === 'error') return <ErrorState message={features.message} onRetry={features.reload} />
  if (features.data.results.length === 0) return <p>This environment has no features.</p>

  return (
    <>
      <Table columns={featureColumns} rows={features.data.results} rowKey={(row) => row.id} />
      <Pagination
        page={features.data.page}
        hasNext={features.data.has_next}
        count={features.data.count}
        onPageChange={setPage}
      />
      <p>
        <small>
          Raw remote configuration values are never returned by this route (see
          backend/app/integrations/feature_models.py); only enabled state and value type are shown.
        </small>
      </p>
    </>
  )
}

export function EnvironmentExplorerPage() {
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null)
  const [selectedEnvironmentId, setSelectedEnvironmentId] = useState<number | null>(null)

  return (
    <div className={styles.stack}>
      <Card title="Projects">
        <ProjectsSection
          selectedId={selectedProjectId}
          onSelect={(id) => {
            setSelectedProjectId(id)
            setSelectedEnvironmentId(null)
          }}
        />
      </Card>

      {selectedProjectId !== null && (
        <Card title="Environments">
          <EnvironmentsSection
            projectId={selectedProjectId}
            selectedId={selectedEnvironmentId}
            onSelect={setSelectedEnvironmentId}
          />
        </Card>
      )}

      {selectedProjectId !== null && selectedEnvironmentId !== null && (
        <Card title="Feature states">
          <FeaturesSection projectId={selectedProjectId} environmentId={selectedEnvironmentId} />
        </Card>
      )}
    </div>
  )
}
