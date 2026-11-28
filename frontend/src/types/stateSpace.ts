/**
 * TypeScript mirrors of the backend's F05-F09 domain models.
 *
 * These are hand-copied from the actual Python source, not guessed:
 *   F05 backend/app/state_generator.py   (ConfigurationState, BooleanStateSpace)
 *   F06 backend/app/graph_models.py,
 *       backend/app/state_graph.py        (StateTransition, StateGraph)
 *   F07 backend/app/pairwise_coverage.py,
 *       backend/app/pairwise_generator.py (PairwiseCoverage, PairwiseResult)
 *   F08 backend/app/constraint_models.py,
 *       backend/app/constraint_engine.py  (FlagCondition, ForbiddenCombination,
 *                                          ConstraintSet, StateValidation,
 *                                          ConstraintResult)
 *   F09 backend/app/sequence_models.py,
 *       backend/app/sequence_generator.py (CandidateSequence,
 *                                          SequenceGenerationResult)
 *
 * IMPORTANT: F05 and F06 now have real HTTP routes — POST /api/planning/states
 * and POST /api/planning/graph (backend/app/planning_router.py, wired in
 * backend/app/main.py) — and src/api/planning.ts calls them; see
 * src/types/planning.ts for that route's actual wire-format types and
 * src/features/state-space/live/ for the integration. F07-F09 still have no
 * HTTP route (backend/app/main.py only additionally defines /health,
 * /api/connection, /api/projects, /api/environments, /api/features,
 * /api/targets[/{id}], /api/compatibility). These three stay preview-only
 * until a route exists; see frontend/README.md for their proposed contracts.
 * Do not add a fetch function for F07-F09 that calls a path matching these
 * types until the backend actually implements it.
 */

// Shared local resource bounds (mirrors backend/app/state_generator.py and
// backend/app/constraint_models.py exactly). These are application policy
// limits, not Flagsmith API limits.
export const MAX_FLAGS = 10
export const MAX_CASES = 1024
export const MAX_EDGES = MAX_CASES * MAX_FLAGS // 10240, per backend/app/state_graph.py
export const MAX_CONSTRAINTS = 32
export const MAX_CONDITIONS_PER_RULE = MAX_FLAGS
export const MAX_SEQUENCE_LENGTH = MAX_FLAGS
export const MAX_CANDIDATE_ORDERS = 1024

// --- F05 ---------------------------------------------------------------

/** One (flag_id, enabled) pair. Order matches sorted flag_ids, not caller order. */
export type FlagAssignment = readonly [flagId: number, value: boolean]

export interface ConfigurationState {
  /** Canonical "state-v1-<sha256>" fingerprint computed by the backend. */
  stateId: string
  assignments: readonly FlagAssignment[]
}

// --- F06 -----------------------------------------------------------------

/**
 * The backend's StateTransition.status is always the literal "possible" —
 * enumerating a transition never means it was executed or verified safe.
 *
 * The frontend graph legend additionally distinguishes the outcomes a real
 * experiment runner (F10/F11) will eventually produce: untested, passing,
 * failing, unknown. No backend route produces these yet; they exist here so
 * the graph component's color/status vocabulary is ready for that data and
 * is never silently reused to mean something the backend didn't say.
 */
export type TransitionStatus = 'possible' | 'untested' | 'passing' | 'failing' | 'unknown'

export interface StateTransition {
  /**
   * `${sourceId}->${targetId}` — mirrors StateTransition.edge_id in
   * backend/app/graph_models.py exactly. For backend-sourced data this is
   * the canonical edge_id returned by POST /api/planning/graph verbatim;
   * the local preview engine computes the identical formula over its own
   * (differently-prefixed) ids, so this field is always populated and
   * usable as a stable key regardless of data source.
   */
  edgeId: string
  sourceId: string
  targetId: string
  flagId: number
  previousValue: boolean
  newValue: boolean
  /** Always "possible" for anything actually produced by F06. */
  status: TransitionStatus
}

export interface StateGraph {
  flagIds: readonly number[]
  nodes: ReadonlyMap<string, ConfigurationState>
  /** Outgoing edges per node id, mirroring the backend's adjacency map. */
  adjacency: ReadonlyMap<string, readonly StateTransition[]>
}

// --- F07 -----------------------------------------------------------------

export type PairInteraction = readonly [FlagAssignment, FlagAssignment]

export interface PairwiseCoverage {
  exhaustiveStateCount: number
  feasibleStateCount: number
  selectedStateCount: number
  requiredPairs: readonly PairInteraction[]
  coveredPairs: readonly PairInteraction[]
  uncoveredPairs: readonly PairInteraction[]
  /** null means "not applicable" (no required pairs), never a fabricated 100%. */
  coveragePercentage: number | null
  reductionPercentage: number
  feasibleReductionPercentage: number | null
}

export interface PairwiseResult {
  selectedStates: readonly ConfigurationState[]
  coverage: PairwiseCoverage
  algorithm: 'deterministic_greedy_set_cover'
  /** The backend never claims a provably minimal suite. */
  optimality: 'not_proven'
}

// --- F08 -----------------------------------------------------------------

export interface FlagCondition {
  flagId: number
  value: boolean
}

export interface ForbiddenCombination {
  ruleId: string
  kind: 'forbid'
  /** A configuration violates this rule only when every condition matches. */
  conditions: readonly FlagCondition[]
}

export interface ConstraintSet {
  rules: readonly ForbiddenCombination[]
}

export interface StateValidation {
  state: ConfigurationState
  satisfiedConstraints: readonly string[]
  violatedConstraints: readonly string[]
  isValid: boolean
}

export interface ConstraintResult {
  evaluations: readonly StateValidation[]
  feasibleStateIds: ReadonlySet<string>
  feasiblePairs: readonly PairInteraction[]
  impossiblePairs: readonly PairInteraction[]
}

// --- F09 -----------------------------------------------------------------

export interface CandidateSequence {
  initialStateId: string
  transitions: readonly StateTransition[]
  /** Always "candidate": a generated plan, never executed or verified safe. */
  status: 'candidate'
  stateIds: readonly string[]
  targetStateId: string
  sequenceId: string
}

export interface SequenceGenerationResult {
  sequences: readonly CandidateSequence[]
  candidateOrderCount: number
  blockedOrderCount: number
  status: 'generated' | 'unchanged' | 'no_monotonic_path'
}
