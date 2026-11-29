import { Badge } from '../../../components/ui'
import type { ConstraintResult } from '../../../types/stateSpace'
import { shortStateId } from '../stateIdDisplay'

interface ConstraintResultSummaryProps {
  result: ConstraintResult
}

/**
 * "Valid" here means "satisfies the declared rules", not "experimentally
 * safe" — the same distinction F08's own StateValidation.is_valid docstring
 * draws. Rejected states are still listed, mirroring the backend's choice to
 * retain them for future authorized negative testing rather than discard them.
 */
export function ConstraintResultSummary({ result }: ConstraintResultSummaryProps) {
  const rejectedCount = result.evaluations.length - result.feasibleStateIds.size

  return (
    <div>
      {/* "neutral"/"warning" rather than "passed"/"failed": constraint
          satisfaction is not a test outcome, and Badge's passed/failed tones
          are reserved app-wide for real executed-test evidence. */}
      <p>
        <Badge tone="neutral">{result.feasibleStateIds.size} feasible</Badge>{' '}
        <Badge tone="warning">{rejectedCount} rejected</Badge>{' '}
        <Badge tone="untested">{result.impossiblePairs.length} impossible pair interactions</Badge>
      </p>
      {rejectedCount > 0 && (
        <details>
          <summary>Rejected states ({rejectedCount})</summary>
          <ul>
            {result.evaluations
              .filter((row) => !row.isValid)
              .map((row) => (
                <li key={row.state.stateId}>
                  {shortStateId(row.state.stateId)} — violates{' '}
                  {row.violatedConstraints.join(', ')}
                </li>
              ))}
          </ul>
        </details>
      )}
    </div>
  )
}
