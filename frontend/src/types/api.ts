/**
 * TypeScript mirrors of the backend's Pydantic response models.
 *
 * These interfaces are copied by hand from the actual route return types in
 * backend/app/main.py and the modules it imports (integrations/flagsmith.py,
 * integrations/feature_models.py, target_registry.py, targets.py,
 * compatibility_models.py) — not guessed. Keep them in sync with the backend;
 * do not add fields the backend does not actually return.
 */

// GET /api/connection
export interface ConnectionResult {
  connected: boolean
  code: string
}

// GET /api/projects
export interface ProjectSummary {
  id: number
  name: string
  organisation: number
}

// GET /api/environments
export interface EnvironmentSummary {
  id: number
  name: string
  project: number
}

export interface EnvironmentPage {
  count: number
  page: number
  has_next: boolean
  results: EnvironmentSummary[]
}

// GET /api/features
export type RemoteValueType = 'string' | 'integer' | 'boolean' | 'null'

export interface FeatureSummary {
  id: number
  name: string
  project: number
  state_available: boolean
  enabled: boolean | null
  value_type: RemoteValueType | null
}

export interface FeaturePage {
  count: number
  page: number
  has_next: boolean
  results: FeatureSummary[]
}

// POST /api/targets request body
export interface ResetContract {
  path: string
  method: 'POST'
}

export interface ObservationContract {
  path: string
  method: 'GET'
}

export interface TargetRegistrationRequest {
  name: string
  base_url: string
  reset: ResetContract
  observation: ObservationContract
}

// GET/POST /api/targets, GET /api/targets/{id}
export interface RegisteredTarget {
  id: string
  registration: TargetRegistrationRequest
}

// GET /api/compatibility
export type CapabilityStatus = 'verified' | 'unsupported' | 'untested' | 'failed'

export type CapabilityName =
  | 'connection'
  | 'projects_read'
  | 'environments_read'
  | 'feature_states_read'
  | 'configuration_write'
  | 'target_registration'
  | 'target_observation'
  | 'target_reset'

// Mirrors ReasonCode in backend/app/compatibility_models.py exactly, so a
// backend reason-code typo or addition is caught at compile time instead of
// silently rendering as an opaque string.
export type ReasonCode =
  | 'read_succeeded'
  | 'declaration_registered'
  | 'not_probed_read_only'
  | 'prerequisite_not_verified'
  | 'selection_not_observed'
  | 'no_available_feature_state'
  | 'target_not_selected'
  | 'target_not_found'
  | 'explicitly_unsupported'
  | 'missing_credentials'
  | 'authentication_failed'
  | 'permission_denied'
  | 'endpoint_not_found'
  | 'timeout'
  | 'transport_error'
  | 'rate_limited'
  | 'invalid_request'
  | 'invalid_json'
  | 'unexpected_status'
  | 'unexpected_response'
  | 'unsupported_path'

export interface CapabilityResult {
  capability: CapabilityName
  status: CapabilityStatus
  reason: ReasonCode
}

export interface VersionResult {
  value: null
  status: 'untested'
  reason: 'no_verified_version_contract'
}

export interface CompatibilityReport {
  scope: 'read_only_discovery'
  project_id: number
  environment_id: number
  target_id: string | null
  read_status: 'verified' | 'partial' | 'failed' | 'untested'
  version: VersionResult
  capabilities: CapabilityResult[]
}
