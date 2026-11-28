import styles from './Spinner.module.css'

interface SpinnerProps {
  label?: string
}

/** A single reusable loading indicator, used instead of ad-hoc "Loading..." text. */
export function Spinner({ label = 'Loading…' }: SpinnerProps) {
  return (
    <div className={styles.row} role="status">
      <span className={styles.spinner} aria-hidden="true" />
      <span>{label}</span>
    </div>
  )
}
