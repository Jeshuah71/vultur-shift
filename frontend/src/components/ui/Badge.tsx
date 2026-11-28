import type { ReactNode } from 'react'
import styles from './Badge.module.css'

/**
 * Status vocabulary shared by every result view in Vultur Shift
 * (docs/PRODUCT_REQUIREMENTS.md requires accurate unsupported/not-run/
 * blocked/error/failed/passed/restoration labeling). A badge is always
 * rendered with its text children, never color alone, for accessibility.
 */
export type BadgeTone = 'passed' | 'failed' | 'warning' | 'untested' | 'neutral'

interface BadgeProps {
  tone: BadgeTone
  children: ReactNode
}

export function Badge({ tone, children }: BadgeProps) {
  return <span className={`${styles.badge} ${styles[tone]}`}>{children}</span>
}
