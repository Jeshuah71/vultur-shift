import { Badge, Button, Table, type Column } from '../../../components/ui'
import type { ConfigurationState } from '../../../types/stateSpace'
import type { FlagRef } from '../flagRef'
import styles from './ConfigurationStateTable.module.css'

interface ConfigurationStateTableProps {
  states: readonly ConfigurationState[]
  flags: readonly FlagRef[]
  initialStateId: string | null
  targetStateId: string | null
  onSetInitial: (stateId: string) => void
  onSetTarget: (stateId: string) => void
}

/**
 * One row per generated F05 configuration. Flag columns are generated
 * dynamically from the current selection so the table scales from 1 to
 * MAX_FLAGS columns without hand-written column definitions per count.
 */
export function ConfigurationStateTable({
  states,
  flags,
  initialStateId,
  targetStateId,
  onSetInitial,
  onSetTarget,
}: ConfigurationStateTableProps) {
  const columns: Column<ConfigurationState>[] = [
    {
      header: 'State',
      render: (row) => <span className={styles.idCell}>{row.stateId.replace('preview-state-', '')}</span>,
    },
    ...flags.map((flag) => ({
      header: flag.name,
      render: (row: ConfigurationState) => {
        const value = row.assignments.find(([id]) => id === flag.id)?.[1] ?? false
        // "neutral" on both branches deliberately: a flag's own on/off value
        // is never a test outcome, and Badge's passed/failed tones are
        // reserved app-wide for real executed-test evidence (e.g. F04
        // Compatibility Check) — reusing them here risked a visual misread.
        return <Badge tone="neutral">{value ? 'on' : 'off'}</Badge>
      },
    })),
    {
      header: 'Role',
      render: (row) => {
        if (row.stateId === initialStateId) return <Badge tone="untested">Initial</Badge>
        if (row.stateId === targetStateId) return <Badge tone="warning">Target</Badge>
        return null
      },
    },
    {
      header: 'Use for sequence',
      render: (row) => (
        <div className={styles.actions}>
          <Button variant="ghost" onClick={() => onSetInitial(row.stateId)}>
            Set initial
          </Button>
          <Button variant="ghost" onClick={() => onSetTarget(row.stateId)}>
            Set target
          </Button>
        </div>
      ),
    },
  ]

  return <Table columns={columns} rows={[...states]} rowKey={(row) => row.stateId} />
}
