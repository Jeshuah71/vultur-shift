import { MalformedResponseError, request } from './client'

export type ConsistencyFeature = 'credit_limit' | 'policy_label' | 'lab_switch'
export interface ConsistencyRequest {
  feature: ConsistencyFeature
  timeout_ms: number
  poll_ms: number
  max_polls: number
  instances: { name: string; ttl_ms: number }[]
}
export type TypedValue = { kind: 'string'; value: string } | { kind: 'integer'; value: number } | { kind: 'boolean'; value: boolean } | { kind: 'null'; value: null }
export interface EffectiveConfiguration { feature_id: number; feature_state_id: number; value: TypedValue }
export interface InstanceReading {
  instance_id: string; name: string; after_ack_ms: number
  status: 'stale' | 'unavailable' | 'inconsistent' | 'converged' | 'late'
  configuration: EffectiveConfiguration[]; cache_hit: boolean | null; differing_feature_ids: number[]
}
export interface ObservationFrame { after_ack_ms: number; readings: InstanceReading[]; agreement: 'divergent' | 'converged' | 'uniform_stale' | 'uniform_inconsistent' | 'unknown' }
export interface PropagationSample { instance_id: string; name: string; ttl_ms: number; first_expected_ms: number | null; stale_reads: number; unavailable_reads: number; late_reads: number; censored: boolean }
export interface ObservedWindow { first_divergent_ms: number; last_divergent_ms: number; first_later_converged_ms: number | null; first_later_agreement_ms: number | null; ended_in: 'expected' | 'uniform_stale' | 'uniform_inconsistent' | null; censored: boolean; incomplete_observations: boolean }
/** Inspected wire contract: backend/app/consistency_models.py. */
export interface ConsistencyReportWire {
  report_id: string; mutation_experiment_id: string; target_id: string; scope_fingerprint: string
  context: 'environment-default:controlled-scalar-v1'; request: ConsistencyRequest
  baseline: EffectiveConfiguration[]; expected: EffectiveConfiguration[]
  control_outcome: 'matched' | 'mismatch' | 'unresolved'
  control_code: 'completed' | 'authorization_denied' | 'remote_experiment_failed'
  acknowledgement: 'acknowledged' | 'not_acknowledged'; mutation_ack_elapsed_ms: number | null
  outcome: 'converged' | 'non_converged' | 'uncertain' | 'cancelled'
  stop_reason: 'converged' | 'timeout' | 'poll_budget' | 'cancelled' | 'error'
  recovery: 'verified' | 'blocked' | 'manual_required' | 'incomplete' | 'not_required'
  timeline: ObservationFrame[]; propagation: PropagationSample[]; windows: ObservedWindow[]
  mode: 'controlled_actual_ttl_cache'; live_flagsmith_sdk: 'unverified'; limitations: string[]
}
export interface ConsistencyReport { id: string; mutationId: string; evidence: ConsistencyReportWire }
export interface ConsistencyPage { records: ConsistencyReport[]; nextAfter: string | null }

const object = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v) && v >= 0
const integer = (v: unknown): v is number => finite(v) && Number.isSafeInteger(v)
const nullableTime = (v: unknown) => v === null || finite(v)
const uuid = (v: unknown): v is string => typeof v === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v) && v !== '00000000-0000-0000-0000-000000000000'
const oneOf = (v: unknown, choices: readonly string[]) => typeof v === 'string' && choices.includes(v)
const array = (v: unknown, predicate: (item: unknown) => boolean, max: number, min = 0) => Array.isArray(v) && v.length >= min && v.length <= max && v.every(predicate)
function typed(v: unknown): boolean {
  if (!object(v)) return false
  return (v.kind === 'string' && typeof v.value === 'string' && v.value.length <= 4096) ||
    (v.kind === 'integer' && typeof v.value === 'number' && Number.isSafeInteger(v.value)) ||
    (v.kind === 'boolean' && typeof v.value === 'boolean') || (v.kind === 'null' && v.value === null)
}
function configuration(v: unknown): boolean { return object(v) && integer(v.feature_id) && v.feature_id > 0 && integer(v.feature_state_id) && v.feature_state_id > 0 && typed(v.value) }
function policy(v: unknown): boolean { return object(v) && typeof v.name === 'string' && /^[a-z][a-z0-9-]{0,31}$/.test(v.name) && integer(v.ttl_ms) && v.ttl_ms <= 1000 }
function declaration(v: unknown): boolean {
  return object(v) && oneOf(v.feature, ['credit_limit', 'policy_label', 'lab_switch']) && integer(v.timeout_ms) && v.timeout_ms >= 20 && v.timeout_ms <= 2000 && integer(v.poll_ms) && v.poll_ms >= 5 && v.poll_ms <= 100 && v.poll_ms <= v.timeout_ms && integer(v.max_polls) && v.max_polls >= 2 && v.max_polls <= 64 && array(v.instances, policy, 4, 2)
}
function reading(v: unknown): boolean {
  return object(v) && uuid(v.instance_id) && typeof v.name === 'string' && finite(v.after_ack_ms) && oneOf(v.status, ['stale', 'unavailable', 'inconsistent', 'converged', 'late']) && array(v.configuration, configuration, 10) && (v.cache_hit === null || typeof v.cache_hit === 'boolean') && array(v.differing_feature_ids, integer, 10) && (v.status === 'unavailable' ? (v.configuration as unknown[]).length === 0 : (v.configuration as unknown[]).length > 0)
}
function frame(v: unknown): boolean { return object(v) && finite(v.after_ack_ms) && array(v.readings, reading, 4, 2) && oneOf(v.agreement, ['divergent', 'converged', 'uniform_stale', 'uniform_inconsistent', 'unknown']) }
function sample(v: unknown): boolean { return object(v) && uuid(v.instance_id) && typeof v.name === 'string' && integer(v.ttl_ms) && nullableTime(v.first_expected_ms) && integer(v.stale_reads) && integer(v.unavailable_reads) && integer(v.late_reads) && typeof v.censored === 'boolean' }
function window(v: unknown): boolean { return object(v) && finite(v.first_divergent_ms) && finite(v.last_divergent_ms) && nullableTime(v.first_later_converged_ms) && nullableTime(v.first_later_agreement_ms) && (v.ended_in === null || oneOf(v.ended_in, ['expected', 'uniform_stale', 'uniform_inconsistent'])) && typeof v.censored === 'boolean' && typeof v.incomplete_observations === 'boolean' }
export function decodeConsistencyReport(value: unknown): ConsistencyReport {
  const v = value
  if (!object(v) || !uuid(v.report_id) || !uuid(v.mutation_experiment_id) || !uuid(v.target_id) || typeof v.scope_fingerprint !== 'string' || !/^[0-9a-f]{64}$/.test(v.scope_fingerprint) || v.context !== 'environment-default:controlled-scalar-v1' || !declaration(v.request) || !array(v.baseline, configuration, 10) || !array(v.expected, configuration, 10, 1) || !oneOf(v.control_outcome, ['matched', 'mismatch', 'unresolved']) || !oneOf(v.control_code, ['completed', 'authorization_denied', 'remote_experiment_failed']) || !oneOf(v.acknowledgement, ['acknowledged', 'not_acknowledged']) || !nullableTime(v.mutation_ack_elapsed_ms) || !oneOf(v.outcome, ['converged', 'non_converged', 'uncertain', 'cancelled']) || !oneOf(v.stop_reason, ['converged', 'timeout', 'poll_budget', 'cancelled', 'error']) || !oneOf(v.recovery, ['verified', 'blocked', 'manual_required', 'incomplete', 'not_required']) || !array(v.timeline, frame, 64) || !array(v.propagation, sample, 4, 2) || !array(v.windows, window, 64) || v.mode !== 'controlled_actual_ttl_cache' || v.live_flagsmith_sdk !== 'unverified' || !array(v.limitations, x => typeof x === 'string', 64)) throw new MalformedResponseError('/api/consistency/experiments')
  const wire = v as unknown as ConsistencyReportWire
  return { id: wire.report_id, mutationId: wire.mutation_experiment_id, evidence: wire }
}
export async function listConsistency(after?: string, signal?: AbortSignal): Promise<ConsistencyPage> {
  const value = await request<unknown>('/api/consistency/experiments', { query: { limit: 20, after }, signal })
  if (!object(value) || !Array.isArray(value.records) || value.records.length > 20 || !(value.next_after === null || uuid(value.next_after))) throw new MalformedResponseError('/api/consistency/experiments')
  return { records: value.records.map(decodeConsistencyReport), nextAfter: value.next_after as string | null }
}
export async function getConsistency(id: string, signal?: AbortSignal): Promise<ConsistencyReport> {
  if (!uuid(id)) throw new Error('Invalid consistency report identifier')
  return decodeConsistencyReport(await request<unknown>(`/api/consistency/experiments/${id}`, { signal }))
}
export async function runConsistency(body: ConsistencyRequest, signal?: AbortSignal): Promise<ConsistencyReport> {
  if (!declaration(body)) throw new Error('Invalid consistency declaration')
  return decodeConsistencyReport(await request<unknown>('/api/consistency/experiments', { method: 'POST', body, signal }))
}
export async function consistencyAvailable(signal?: AbortSignal): Promise<boolean> {
  const value = await request<unknown>('/api/experiments/capabilities', { signal })
  if (!object(value) || typeof value.enabled !== 'boolean' || value.live_writes !== false || value.live_integration !== 'unverified' || value.mode !== 'controlled') throw new MalformedResponseError('/api/experiments/capabilities')
  return value.enabled
}
