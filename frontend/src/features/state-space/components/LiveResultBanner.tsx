import { ServerCog } from 'lucide-react'
import type { ReactNode } from 'react'
import styles from './LiveResultBanner.module.css'

interface LiveResultBannerProps {
  children: ReactNode
}

/**
 * Shown above any backend-generated planning result, distinguishing it from
 * the local preview (PreviewBanner.tsx) in both wording and color — this is
 * real data from a POST /api/planning/* call, not a simulation. Deliberately
 * uses an accent/secondary color rather than the app's "passed" green: a
 * real backend result is still only a *possible* configuration/transition
 * (or, for F07/F08, a mathematical coverage/feasibility result), never
 * evidence that anything was executed, tested, or safe
 * (backend/app/planning_router.py's own closing comment: "Planning does not
 * establish ... transition safety").
 *
 * Callers supply the endpoint-specific sentence as `children` so this one
 * component serves the Graph/Pairwise/Constraints/Sequences sections
 * without hardcoding which feature produced the data.
 */
export function LiveResultBanner({ children }: LiveResultBannerProps) {
  return (
    <div className={styles.banner} role="note">
      <ServerCog size={16} className={styles.icon} aria-hidden="true" />
      <span>{children}</span>
    </div>
  )
}
