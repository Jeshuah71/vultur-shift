import { useState } from 'react'
import { Badge, Button } from '../../../components/ui'
import type { SequenceGenerationResult } from '../../../types/stateSpace'
import { flagLabel, type FlagRef } from '../flagRef'
import { shortStateId } from '../stateIdDisplay'
import styles from './SequenceResultView.module.css'

interface SequenceResultViewProps {
  result: SequenceGenerationResult
  flags: readonly FlagRef[]
}

/** Rendered per "page" of sequences, not all up to 720 at once. */
const PAGE_SIZE = 20

/**
 * Shared presentational view for a generated F09 sequence result — used by
 * both the local preview (TransitionSequencePanel.tsx) and the live backend
 * (live/LiveSequenceSection.tsx), since both ultimately produce the same
 * SequenceGenerationResult shape (src/types/stateSpace.ts) once converted.
 *
 * Bounded rendering: a 6-flag selection can legitimately produce 720
 * candidate sequences (6! orders) in one response (verified against the
 * real backend). Rendering all of them as expanded DOM blocks at once would
 * be thousands of elements on an 8GB machine; this shows one bounded page at
 * a time with an explicit "Show more," rather than virtualizing (no new
 * dependency) or silently truncating (every sequence is still reachable,
 * just not all mounted simultaneously).
 */
export function SequenceResultView({ result, flags }: SequenceResultViewProps) {
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE)
  const visible = result.sequences.slice(0, visibleCount)
  const remaining = result.sequences.length - visible.length

  return (
    <div>
      <p>
        {/* "generated" means a candidate permutation existed, never that
            anything executed — always "neutral", never "passed". */}
        Status: <Badge tone="neutral">{result.status}</Badge> ·{' '}
        {result.candidateOrderCount} candidate order(s), {result.blockedOrderCount} blocked,{' '}
        {result.sequences.length} reached the target.
      </p>

      {visible.map((sequence) => (
        <div key={sequence.sequenceId} className={styles.sequence}>
          <Badge tone="untested">{sequence.status}</Badge>
          <div className={styles.steps}>
            <code>{shortStateId(sequence.initialStateId)}</code>
            {sequence.transitions.map((transition) => (
              <span key={transition.edgeId}>
                <span className={styles.arrow}>→</span>{' '}
                {flagLabel(flags, transition.flagId)}={transition.newValue ? 'on' : 'off'}
              </span>
            ))}
          </div>
        </div>
      ))}

      {remaining > 0 && (
        <div className={styles.showMore}>
          <Button variant="secondary" onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}>
            Show {Math.min(remaining, PAGE_SIZE)} more ({remaining} not shown)
          </Button>
        </div>
      )}
    </div>
  )
}
