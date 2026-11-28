import { useLocation } from 'react-router-dom'
import { getHealth } from '../api/connection'
import { useAsync } from '../api/useAsync'
import { modules } from './modules'
import styles from './Topbar.module.css'

/**
 * Checks GET /health once when the shell mounts to show a lightweight
 * "is the backend process up" indicator, independent of each page's own
 * Flagsmith-specific data (health never checks Flagsmith connectivity —
 * see backend/app/main.py). No polling interval, to avoid an unnecessary
 * background timer on constrained hardware.
 */
function useBackendLiveness() {
  const state = useAsync(() => getHealth(), [])
  return state.status
}

function currentModuleLabel(pathname: string): string {
  const match = modules.find((mod) => (mod.path === '/' ? pathname === '/' : pathname.startsWith(mod.path)))
  return match?.label ?? 'Vultur Shift'
}

export function Topbar() {
  const location = useLocation()
  const liveness = useBackendLiveness()

  const dotClass =
    liveness === 'success' ? styles.dotUp : liveness === 'error' ? styles.dotDown : styles.dotUnknown
  const label =
    liveness === 'success' ? 'Backend reachable' : liveness === 'error' ? 'Backend unreachable' : 'Checking backend…'

  return (
    <header className={styles.topbar}>
      <span className={styles.title}>{currentModuleLabel(location.pathname)}</span>
      <div className={styles.status} role="status">
        <span className={`${styles.dot} ${dotClass}`} aria-hidden="true" />
        <span>{label}</span>
      </div>
    </header>
  )
}
