import { MalformedResponseError, request } from './client'
import type {
  PlanningConstraintRequestBody,
  PlanningConstraintResponse,
  PlanningGraphRequestBody,
  PlanningGraphResponse,
  PlanningPairInteraction,
  PlanningPairwiseRequestBody,
  PlanningPairwiseResponse,
  PlanningSequenceRequestBody,
  PlanningSequenceResponse,
  PlanningStateResponse,
  PlanningStateSpaceRequestBody,
  PlanningStateSpaceResponse,
  PlanningStateValidationResponse,
} from '../types/planning'

function isStateResponse(value: unknown): value is PlanningStateResponse {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    typeof candidate.state_id === 'string' &&
    Array.isArray(candidate.assignments) &&
    candidate.assignments.every(
      (pair) =>
        Array.isArray(pair) &&
        pair.length === 2 &&
        typeof pair[0] === 'number' &&
        typeof pair[1] === 'boolean',
    )
  )
}

function isStateSpaceResponse(value: unknown): value is PlanningStateSpaceResponse {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    Array.isArray(candidate.flag_ids) &&
    typeof candidate.state_count === 'number' &&
    Array.isArray(candidate.states) &&
    candidate.states.every(isStateResponse)
  )
}

function isEdgeResponse(value: unknown): boolean {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    typeof candidate.edge_id === 'string' &&
    typeof candidate.source_id === 'string' &&
    typeof candidate.target_id === 'string' &&
    typeof candidate.flag_id === 'number' &&
    typeof candidate.previous_value === 'boolean' &&
    typeof candidate.new_value === 'boolean' &&
    candidate.status === 'possible'
  )
}

function isGraphResponse(value: unknown): value is PlanningGraphResponse {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    Array.isArray(candidate.flag_ids) &&
    typeof candidate.node_count === 'number' &&
    typeof candidate.edge_count === 'number' &&
    Array.isArray(candidate.nodes) &&
    candidate.nodes.every(isStateResponse) &&
    Array.isArray(candidate.edges) &&
    candidate.edges.every(isEdgeResponse)
  )
}

function isPairInteraction(value: unknown): value is PlanningPairInteraction {
  if (!Array.isArray(value) || value.length !== 2) return false
  return value.every(
    (assignment) =>
      Array.isArray(assignment) &&
      assignment.length === 2 &&
      typeof assignment[0] === 'number' &&
      typeof assignment[1] === 'boolean',
  )
}

function isPairwiseResponse(value: unknown): value is PlanningPairwiseResponse {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  if (
    !Array.isArray(candidate.flag_ids) ||
    !Array.isArray(candidate.selected_states) ||
    !candidate.selected_states.every(isStateResponse) ||
    candidate.algorithm !== 'deterministic_greedy_set_cover' ||
    candidate.optimality !== 'not_proven' ||
    typeof candidate.coverage !== 'object' ||
    candidate.coverage === null
  ) {
    return false
  }

  const coverage = candidate.coverage as Record<string, unknown>
  return (
    typeof coverage.exhaustive_state_count === 'number' &&
    typeof coverage.feasible_state_count === 'number' &&
    typeof coverage.selected_state_count === 'number' &&
    Array.isArray(coverage.required_pairs) &&
    coverage.required_pairs.every(isPairInteraction) &&
    Array.isArray(coverage.covered_pairs) &&
    coverage.covered_pairs.every(isPairInteraction) &&
    Array.isArray(coverage.uncovered_pairs) &&
    coverage.uncovered_pairs.every(isPairInteraction) &&
    (coverage.coverage_percentage === null || typeof coverage.coverage_percentage === 'number') &&
    typeof coverage.reduction_percentage === 'number' &&
    (coverage.feasible_reduction_percentage === null ||
      typeof coverage.feasible_reduction_percentage === 'number')
  )
}

function isStateValidationResponse(value: unknown): value is PlanningStateValidationResponse {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    isStateResponse(candidate.state) &&
    typeof candidate.is_valid === 'boolean' &&
    Array.isArray(candidate.satisfied_constraints) &&
    Array.isArray(candidate.violated_constraints)
  )
}

function isConstraintResponse(value: unknown): value is PlanningConstraintResponse {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    Array.isArray(candidate.flag_ids) &&
    typeof candidate.total_state_count === 'number' &&
    typeof candidate.feasible_state_count === 'number' &&
    typeof candidate.rejected_state_count === 'number' &&
    Array.isArray(candidate.feasible_state_ids) &&
    Array.isArray(candidate.feasible_pairs) &&
    candidate.feasible_pairs.every(isPairInteraction) &&
    Array.isArray(candidate.impossible_pairs) &&
    candidate.impossible_pairs.every(isPairInteraction) &&
    Array.isArray(candidate.evaluations) &&
    candidate.evaluations.every(isStateValidationResponse)
  )
}

function isCandidateSequenceResponse(value: unknown): boolean {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    typeof candidate.sequence_id === 'string' &&
    typeof candidate.initial_state_id === 'string' &&
    typeof candidate.target_state_id === 'string' &&
    Array.isArray(candidate.state_ids) &&
    Array.isArray(candidate.transitions) &&
    candidate.transitions.every(isEdgeResponse) &&
    candidate.status === 'candidate'
  )
}

function isSequenceResponse(value: unknown): value is PlanningSequenceResponse {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    Array.isArray(candidate.flag_ids) &&
    typeof candidate.initial_state_id === 'string' &&
    typeof candidate.target_state_id === 'string' &&
    typeof candidate.candidate_order_count === 'number' &&
    typeof candidate.blocked_order_count === 'number' &&
    typeof candidate.sequence_count === 'number' &&
    (candidate.status === 'generated' ||
      candidate.status === 'unchanged' ||
      candidate.status === 'no_monotonic_path') &&
    Array.isArray(candidate.sequences) &&
    candidate.sequences.every(isCandidateSequenceResponse)
  )
}

/** F05 State Generator (backend/app/planning_router.py). */
export async function getPlanningStates(
  body: PlanningStateSpaceRequestBody,
  signal?: AbortSignal,
): Promise<PlanningStateSpaceResponse> {
  const path = '/api/planning/states'
  const result = await request<unknown>(path, { method: 'POST', body, signal })
  if (!isStateSpaceResponse(result)) throw new MalformedResponseError(path)
  return result
}

/** F06 State Graph; `body.constraints` is applied via F08 before building the graph. */
export async function getPlanningGraph(
  body: PlanningGraphRequestBody,
  signal?: AbortSignal,
): Promise<PlanningGraphResponse> {
  const path = '/api/planning/graph'
  const result = await request<unknown>(path, { method: 'POST', body, signal })
  if (!isGraphResponse(result)) throw new MalformedResponseError(path)
  return result
}

/** F07 Pairwise Generator; `body.constraints` restricts the candidate universe before selection. */
export async function getPlanningPairwise(
  body: PlanningPairwiseRequestBody,
  signal?: AbortSignal,
): Promise<PlanningPairwiseResponse> {
  const path = '/api/planning/pairwise'
  const result = await request<unknown>(path, { method: 'POST', body, signal })
  if (!isPairwiseResponse(result)) throw new MalformedResponseError(path)
  return result
}

/** F08 Constraint Engine. */
export async function getPlanningConstraints(
  body: PlanningConstraintRequestBody,
  signal?: AbortSignal,
): Promise<PlanningConstraintResponse> {
  const path = '/api/planning/constraints'
  const result = await request<unknown>(path, { method: 'POST', body, signal })
  if (!isConstraintResponse(result)) throw new MalformedResponseError(path)
  return result
}

/** F09 Transition Generator; `initial_state_id`/`target_state_id` must be canonical backend state ids. */
export async function getPlanningSequences(
  body: PlanningSequenceRequestBody,
  signal?: AbortSignal,
): Promise<PlanningSequenceResponse> {
  const path = '/api/planning/sequences'
  const result = await request<unknown>(path, { method: 'POST', body, signal })
  if (!isSequenceResponse(result)) throw new MalformedResponseError(path)
  return result
}
