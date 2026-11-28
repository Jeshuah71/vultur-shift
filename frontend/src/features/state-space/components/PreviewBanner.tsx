import { FlaskConical } from 'lucide-react'
import { PREVIEW_DISCLAIMER } from '../preview/PREVIEW_DISCLAIMER'
import styles from './PreviewBanner.module.css'

/**
 * Mandatory disclaimer rendered above every section that shows
 * client-computed preview data (state tables, graph, pairwise coverage,
 * constraint results, transition sequences). F05-F09 have no HTTP route yet
 * (see frontend/README.md's proposed contracts), so every number on this
 * page is a local simulation, not a backend-verified result — this banner is
 * how that stays visible instead of silently implied.
 */
export function PreviewBanner() {
  return (
    <div className={styles.banner} role="note">
      <FlaskConical size={16} className={styles.icon} aria-hidden="true" />
      <span>{PREVIEW_DISCLAIMER}</span>
    </div>
  )
}
