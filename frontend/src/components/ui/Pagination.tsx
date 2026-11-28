import { Button } from './Button'
import styles from './Pagination.module.css'

interface PaginationProps {
  page: number
  hasNext: boolean
  count: number
  onPageChange: (page: number) => void
}

/**
 * Mirrors the backend's own pagination contract exactly: a `page` number
 * and `has_next` boolean (see EnvironmentPage/FeaturePage in
 * backend/app/main.py). The backend fetches one upstream page per call and
 * never follows "next" links itself, so the frontend must drive paging
 * explicitly rather than assuming it can load "all" results.
 */
export function Pagination({ page, hasNext, count, onPageChange }: PaginationProps) {
  return (
    <div className={styles.row}>
      <Button variant="secondary" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
        Previous
      </Button>
      <span>
        Page {page} · {count} total
      </span>
      <Button variant="secondary" disabled={!hasNext} onClick={() => onPageChange(page + 1)}>
        Next
      </Button>
    </div>
  )
}
