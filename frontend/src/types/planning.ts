/**
 * Wire-format types for the real, implemented backend planning endpoints —
 * hand-copied from backend/app/planning_router.py's actual Pydantic models,
 * not guessed. Field names are snake_case exactly as sent over HTTP; this is
 * deliberately a separate "wire" layer from the camelCase internal types in
 * stateSpace.ts (ConfigurationState, StateGraph, ...), which both this live
 * integration and the local preview engine convert into so the rest of the
 * UI (ConfigurationGraph, NodeDetailsPanel, ConfigurationStateTable) works
 * identically regardless of which source produced the data.
 *
 * Routes (see backend/app/main.py: app.include_router(planning_router)):
 *   POST /api/planning/states — StateSpaceRequest -> StateSpaceResponse
 *   POST /api/planning/graph  — GraphRequest -> GraphResponse
 *
 * MAX_BROWSER_FLAG_ID in planning_router.py is (1 << 53) - 1 — JavaScript's
 * Number.MAX_SAFE_INTEGER — because JS numbers cannot represent every
 * signed-64-bit flag id the rest of the backend otherwise allows. This is a
 * stricter bound than MAX_FLAG_ID in stateSpace.ts/state_generator.py; only
 * flag ids within this narrower range may ever reach these two routes.
 */

export const MAX_BROWSER_FLAG_ID = Number.MAX_SAFE_INTEGER

// --- Requests --------------------------------------------------------------

export interface PlanningStateSpaceRequestBody {
  flag_ids: number[]
  max_cases?: number
}

export interface PlanningGraphRequestBody extends PlanningStateSpaceRequestBody {
  max_nodes?: number
  max_edges?: number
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
