import type { ReactNode } from 'react'
import { Button } from './Button'
import styles from './StatePanel.module.css'

interface StatePanelProps {
  title: string
  children?: ReactNode
}

/** No data yet, but nothing is wrong — distinct from ErrorState below. */
export function EmptyState({ title, children }: StatePanelProps) {
  return (
    <div className={styles.panel}>
      <strong className={styles.title}>{title}</strong>
      {children}
    </div>
  )
}

interface ErrorStateProps {
  title?: string
  message: string
  onRetry?: () => void
}

/**
 * A request failed. Showing `message` (produced by describeError in
 * useAsync.ts) rather than a raw error object keeps implementation details
 * and any backend-internal text out of the UI.
 */
export function ErrorState({ title = 'Something went wrong', message, onRetry }: ErrorStateProps) {
  return (
    <div className={`${styles.panel} ${styles.error}`} role="alert">
      <strong className={styles.title}>{title}</strong>
      <span>{message}</span>
      {onRetry ? (
        <Button variant="secondary" onClick={onRetry}>
          Retry
        </Button>
      ) : null}
    </div>
  )
}
