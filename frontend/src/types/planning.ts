/**
 * Wire-format types for the real, implemented backend planning endpoints —
 * hand-copied from backend/app/planning_router.py's actual Pydantic models,
 * not guessed. Field names are snake_case exactly as sent over HTTP; this is
 * deliberately a separate "wire" layer from the camelCase internal types in
 * stateSpace.ts (ConfigurationState, StateGraph, PairwiseResult,
 * ConstraintResult, SequenceGenerationResult, ...), which both this live
 * integration and the local preview engine convert into so the rest of the
 * UI (ConfigurationGraph, NodeDetailsPanel, ConfigurationStateTable,
 * PairwiseCoveragePanel, ConstraintResultSummary, TransitionSequencePanel)
 * works identically regardless of which source produced the data.
 *
 * Routes (see backend/app/main.py: app.include_router(planning_router)):
 *   POST /api/planning/states      — StateSpaceRequest -> StateSpaceResponse
 *   POST /api/planning/graph       — GraphRequest -> GraphResponse
 *   POST /api/planning/pairwise    — PairwiseRequest -> PairwiseResponse
 *   POST /api/planning/constraints — ConstraintRequest -> ConstraintResponse
 *   POST /api/planning/sequences   — SequenceRequest -> SequenceResponse
 *
 * All five are real and implemented; none of F05-F09 is preview-only at the
 * backend-route level anymore (confirmed directly against the running
 * backend, not just by reading source). The frontend still offers an
 * explicit "Local preview" mode (src/features/state-space/preview/) as a
 * deliberate, user-chosen offline fallback — never an automatic one.
 *
 * MAX_BROWSER_FLAG_ID in planning_router.py is (1 << 53) - 1 — JavaScript's
 * Number.MAX_SAFE_INTEGER — because JS numbers cannot represent every
 * signed-64-bit flag id the rest of the backend otherwise allows. This is a
 * stricter bound than MAX_FLAG_ID in stateSpace.ts/state_generator.py; only
 * flag ids within this narrower range may ever reach these five routes.
 */

export const MAX_BROWSER_FLAG_ID = Number.MAX_SAFE_INTEGER

// --- Shared: constraints (F08) ----------------------------------------------
//
// Every one of the five request bodies below that accepts `constraints` uses
// this exact shape (backend/app/constraint_models.py's ConstraintSet). A
// rule is violated only when ALL of its conditions match (conjunction).

export interface PlanningFlagConditionBody {
  flag_id: number
  value: boolean
}

export interface PlanningForbiddenCombinationBody {
  rule_id: string
  kind: 'forbid'
  conditions: PlanningFlagConditionBody[]
}

export interface PlanningConstraintSetBody {
  rules: PlanningForbiddenCombinationBody[]
}

/**
 * `[[flag_id, value], [flag_id, value]]` — backend/app/pairwise_coverage.py's
 * PairInteraction, a 2-tuple of 2-tuples, serialized by Pydantic as nested
 * JSON arrays (confirmed against a real response, not assumed).
 */
export type PlanningPairInteraction = [[number, boolean], [number, boolean]]

// --- Requests ----------------------------------------------------------------

export interface PlanningStateSpaceRequestBody {
  flag_ids: number[]
  max_cases?: number
}

export interface PlanningGraphRequestBody extends PlanningStateSpaceRequestBody {
  max_nodes?: number
  max_edges?: number
  /** Applied via F08's ConstraintEngine before building the graph; omit or send `{rules:[]}` for the unrestricted space. */
  constraints?: PlanningConstraintSetBody
}

export interface PlanningPairwiseRequestBody extends PlanningStateSpaceRequestBody {
  max_selected_states?: number
  constraints?: PlanningConstraintSetBody
}

export interface PlanningConstraintRequestBody extends PlanningStateSpaceRequestBody {
  constraints?: PlanningConstraintSetBody
}

export interface PlanningSequenceRequestBody extends PlanningGraphRequestBody {
  /** Must match backend/app/planning_router.py's pattern exactly: `^state-v1-[0-9a-f]{64}$`. */
  initial_state_id: string
  target_state_id: string
  max_sequence_length?: number
  max_candidate_orders?: number
}

// --- Responses ---------------------------------------------------------------

export interface PlanningStateResponse {
  state_id: string
  assignments: Array<[number, boolean]>
}

export interface PlanningStateSpaceResponse {
  flag_ids: number[]
  state_count: number
  states: PlanningStateResponse[]
}

export interface PlanningEdgeResponse {
  edge_id: string
  source_id: string
  target_id: string
  flag_id: number
  previous_value: boolean
  new_value: boolean
  /** The backend's Pydantic field is a fixed Literal["possible"]; never produces anything else. */
  status: 'possible'
}

export interface PlanningGraphResponse {
  flag_ids: number[]
  node_count: number
  edge_count: number
  nodes: PlanningStateResponse[]
  edges: PlanningEdgeResponse[]
}

export interface PlanningPairwiseCoverageResponse {
  exhaustive_state_count: number
  feasible_state_count: number
  selected_state_count: number
  total_required_pairs: number
  total_covered_pairs: number
  required_pairs: PlanningPairInteraction[]
  covered_pairs: PlanningPairInteraction[]
  uncovered_pairs: PlanningPairInteraction[]
  /** null means "not applicable" (zero required pairs), never a fabricated 100%. */
  coverage_percentage: number | null
  reduction_percentage: number
  feasible_reduction_percentage: number | null
}

export interface PlanningPairwiseResponse {
  flag_ids: number[]
  selected_states: PlanningStateResponse[]
  coverage: PlanningPairwiseCoverageResponse
  algorithm: 'deterministic_greedy_set_cover'
  optimality: 'not_proven'
}

export interface PlanningStateValidationResponse {
  state: PlanningStateResponse
  is_valid: boolean
  satisfied_constraints: string[]
  violated_constraints: string[]
}

export interface PlanningConstraintResponse {
  flag_ids: number[]
  total_state_count: number
  feasible_state_count: number
  rejected_state_count: number
  feasible_pair_count: number
  impossible_pair_count: number
  feasible_state_ids: string[]
  feasible_pairs: PlanningPairInteraction[]
  impossible_pairs: PlanningPairInteraction[]
  evaluations: PlanningStateValidationResponse[]
}

export interface PlanningCandidateSequenceResponse {
  sequence_id: string
  initial_state_id: string
  target_state_id: string
  transition_count: number
  state_ids: string[]
  transitions: PlanningEdgeResponse[]
  status: 'candidate'
}

export interface PlanningSequenceResponse {
  flag_ids: number[]
  initial_state_id: string
  target_state_id: string
  candidate_order_count: number
  blocked_order_count: number
  sequence_count: number
  status: 'generated' | 'unchanged' | 'no_monotonic_path'
  sequences: PlanningCandidateSequenceResponse[]
}
