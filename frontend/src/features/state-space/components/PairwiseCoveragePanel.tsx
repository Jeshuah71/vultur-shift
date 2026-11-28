import { Badge } from '../../../components/ui'
import type { PairwiseResult } from '../../../types/stateSpace'
import { flagLabel, type FlagRef } from '../flagRef'
import styles from './PairwiseCoveragePanel.module.css'

interface PairwiseCoveragePanelProps {
  result: PairwiseResult
  flags: readonly FlagRef[]
}

function formatPercentage(value: number | null): string {
  return value === null ? 'n/a' : `${value.toFixed(1)}%`
}

/**
 * Mirrors exactly the fields F07 actually reports (backend/app/
 * pairwise_coverage.py): a null coveragePercentage means "not applicable"
 * (zero required pairs), never a fabricated 100%. optimality is always
 * "not_proven" — the greedy heuristic never claims a minimal suite.
 */
export function PairwiseCoveragePanel({ result, flags }: PairwiseCoveragePanelProps) {
  const { coverage } = result

  return (
    <div>
      <div className={styles.grid}>
        <div>
          <div className={styles.metric}>{coverage.selectedStateCount}</div>
          <div className={styles.metricLabel}>
            Selected states (of {coverage.feasibleStateCount} feasible, {coverage.exhaustiveStateCount}{' '}
            exhaustive)
          </div>
        </div>
        <div>
          <div className={styles.metric}>{formatPercentage(coverage.coveragePercentage)}</div>
          <div className={styles.metricLabel}>
            Pair coverage ({coverage.coveredPairs.length}/{coverage.requiredPairs.length} interactions)
          </div>
        </div>
        <div>
          <div className={styles.metric}>{coverage.reductionPercentage.toFixed(1)}%</div>
          <div className={styles.metricLabel}>Reduction vs. full state space</div>
        </div>
        <div>
          <div className={styles.metric}>{formatPercentage(coverage.feasibleReductionPercentage)}</div>
          <div className={styles.metricLabel}>Reduction vs. feasible candidates only</div>
        </div>
      </div>

      <p>
        Algorithm: <code>{result.algorithm}</code> · Optimality:{' '}
        <Badge tone="untested">{result.optimality}</Badge>
      </p>

      {coverage.uncoveredPairs.length > 0 && (
        <div>
          <h4>Uncovered interactions ({coverage.uncoveredPairs.length})</h4>
          <ul>
            {coverage.uncoveredPairs.slice(0, 20).map(([a, b]) => (
              <li key={`${a[0]}:${a[1]}|${b[0]}:${b[1]}`}>
                {flagLabel(flags, a[0])}={a[1] ? 'on' : 'off'} AND {flagLabel(flags, b[0])}=
                {b[1] ? 'on' : 'off'}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
