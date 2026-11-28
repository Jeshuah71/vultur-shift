import { MalformedResponseError, request } from './client'
import type {
  PlanningGraphRequestBody,
  PlanningGraphResponse,
  PlanningStateResponse,
  PlanningStateSpaceRequestBody,
  PlanningStateSpaceResponse,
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

/** F05 State Generator: POST /api/planning/graph's sibling endpoint, reused as-is (backend/app/planning_router.py). */
export async function getPlanningStates(
  body: PlanningStateSpaceRequestBody,
  signal?: AbortSignal,
): Promise<PlanningStateSpaceResponse> {
  const path = '/api/planning/states'
  const result = await request<unknown>(path, { method: 'POST', body, signal })
  if (!isStateSpaceResponse(result)) throw new MalformedResponseError(path)
  return result
}

/** F06 State Graph: reuses build_state_graph internally (backend/app/planning_router.py). */
export async function getPlanningGraph(
  body: PlanningGraphRequestBody,
  signal?: AbortSignal,
): Promise<PlanningGraphResponse> {
  const path = '/api/planning/graph'
  const result = await request<unknown>(path, { method: 'POST', body, signal })
  if (!isGraphResponse(result)) throw new MalformedResponseError(path)
  return result
}
