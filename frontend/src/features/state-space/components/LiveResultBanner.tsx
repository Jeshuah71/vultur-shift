import { ServerCog } from 'lucide-react'
import styles from './LiveResultBanner.module.css'

/**
 * Shown above backend-generated F05/F06 output, distinguishing it from the
 * local preview (PreviewBanner.tsx) in both wording and color — this is
 * real data from POST /api/planning/states and /api/planning/graph, not a
 * simulation. Deliberately uses an accent/secondary color rather than the
 * app's "passed" green: a real backend result is still only a *possible*
 * configuration/transition, never evidence that anything was executed,
 * tested, or safe (backend/app/planning_router.py's own closing comment:
 * "Planning does not establish ... transition safety").
 */
export function LiveResultBanner() {
  return (
    <div className={styles.banner} role="note">
      <ServerCog size={16} className={styles.icon} aria-hidden="true" />
      <span>
        Backend-generated — real F05/F06 output from <code>POST /api/planning/graph</code>. Transitions
        shown are possible one-flag changes, not executed, tested or proven safe.
      </span>
    </div>
  )
}
