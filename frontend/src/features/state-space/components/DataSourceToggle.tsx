import styles from './DataSourceToggle.module.css'

export type DataSource = 'live' | 'preview'

interface DataSourceToggleProps {
  value: DataSource
  onChange: (value: DataSource) => void
}

/**
 * An explicit, user-driven choice between the real backend (POST
 * /api/planning/states and /graph) and the local preview engine — never
 * switched automatically. In particular, a failed backend request must
 * never silently flip this to "preview": the error state offers a Retry,
 * and only the user choosing this toggle changes the data source.
 */
export function DataSourceToggle({ value, onChange }: DataSourceToggleProps) {
  return (
    <div className={styles.group} role="radiogroup" aria-label="State Graph data source">
      <button
        type="button"
        role="radio"
        aria-checked={value === 'live'}
        className={`${styles.option} ${value === 'live' ? styles.optionActive : ''}`}
        onClick={() => onChange('live')}
      >
        Live backend
      </button>
      <button
        type="button"
        role="radio"
        aria-checked={value === 'preview'}
        className={`${styles.option} ${value === 'preview' ? styles.optionActive : ''}`}
        onClick={() => onChange('preview')}
      >
        Local preview
      </button>
    </div>
  )
}
