import { Badge, Button, Table, type Column } from '../../../components/ui'
import type { ConfigurationState } from '../../../types/stateSpace'
import type { FlagRef } from '../flagRef'
import { shortStateId } from '../stateIdDisplay'
import styles from './ConfigurationStateTable.module.css'

interface ConfigurationStateTableProps {
  states: readonly ConfigurationState[]
  flags: readonly FlagRef[]
  initialStateId?: string | null
  targetStateId?: string | null
  /**
   * Omitted entirely for backend-sourced tables: F09 Transition Sequences
   * has no backend endpoint yet and always plans over the local preview
   * graph (see StateSpaceExplorerPage.tsx), so wiring "Set initial/target"
   * to a real backend state id here would silently mix a canonical id into
   * logic that only understands preview ids. The column is only rendered
   * when both handlers are provided.
   */
  onSetInitial?: (stateId: string) => void
  onSetTarget?: (stateId: string) => void
}

/**
 * One row per generated F05 configuration. Flag columns are generated
 * dynamically from the current selection so the table scales from 1 to
 * MAX_FLAGS columns without hand-written column definitions per count.
 */
export function ConfigurationStateTable({
  states,
  flags,
  initialStateId = null,
  targetStateId = null,
  onSetInitial,
  onSetTarget,
}: ConfigurationStateTableProps) {
  const columns: Column<ConfigurationState>[] = [
    {
      header: 'State',
      render: (row) => <span className={styles.idCell}>{shortStateId(row.stateId)}</span>,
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
    ...(onSetInitial && onSetTarget
      ? [
          {
            header: 'Use for sequence',
            render: (row: ConfigurationState) => (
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
      : []),
  ]

  return <Table columns={columns} rows={[...states]} rowKey={(row) => row.stateId} />
}
