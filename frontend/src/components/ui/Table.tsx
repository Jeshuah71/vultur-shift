import type { ReactNode } from 'react'
import styles from './Table.module.css'

/**
 * A column knows both its header label and how to render a cell for a row
 * of type T. Declaring `Column<T>` as a generic lets every page define its
 * own row shape (ProjectSummary, FeatureSummary, ...) while reusing one
 * table implementation and one set of styles.
 */
export interface Column<T> {
  header: string
  render: (row: T) => ReactNode
}

interface TableProps<T> {
  columns: Column<T>[]
  rows: T[]
  rowKey: (row: T) => string | number
}

export function Table<T>({ columns, rows, rowKey }: TableProps<T>) {
  return (
    <div className={styles.wrapper}>
      <table className={styles.table}>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.header}>{column.header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)}>
              {columns.map((column) => (
                <td key={column.header}>{column.render(row)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
