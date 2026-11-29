import { MalformedResponseError, request } from './client'

export type Json = null | boolean | number | string | Json[] | { [key: string]: Json }
export type EvidenceDocument = { [key: string]: Json }
export interface ReleaseStep { source_state_id: string; target_state_id: string; flag_id: number; previous_value: boolean; new_value: boolean; evidence_ids: string[] }
export interface ReleasePath extends EvidenceDocument {
  plan_id: string; status: string; reason: string; initial_state_id: string; target_state_id: string
  steps: (ReleaseStep & EvidenceDocument)[]; evidence_ids: string[]; limitations: string[]; prerequisites: string[]; recovery_considerations: string[]
}
function json(value: unknown): value is Json {
  return value === null || typeof value === 'string' || typeof value === 'boolean' || (typeof value === 'number' && Number.isFinite(value)) || (Array.isArray(value) ? value.every(json) : typeof value === 'object' && Object.values(value).every(json))
}
export function document(value: unknown, required: Record<string, 'string' | 'number' | 'boolean' | 'array'>, path: string): EvidenceDocument {
  if (!value || typeof value !== 'object' || Array.isArray(value) || !json(value)) throw new MalformedResponseError(path)
  const result = value as EvidenceDocument
  for (const [key, kind] of Object.entries(required)) {
    if (kind === 'array' ? !Array.isArray(result[key]) : typeof result[key] !== kind) throw new MalformedResponseError(path)
  }
  return result
}
export async function intelligence(path: string, required: Record<string, 'string' | 'number' | 'boolean' | 'array'>, body?: unknown, signal?: AbortSignal): Promise<EvidenceDocument> {
  const url = `/api/experiments/${path}`
  const result = document(await request<unknown>(url, { method: body === undefined ? 'GET' : 'POST', body, signal }), required, url)
  if ((path === 'remote-config' || /^remote-config\/[^/]+$/.test(path)) && (result.mode !== 'controlled_typed_scalar' || result.live_integration !== 'unverified')) throw new MalformedResponseError(url)
  return result
}
export async function releasePlan(path: string, body?: unknown, signal?: AbortSignal): Promise<ReleasePath> {
  const value = await intelligence(path, { plan_id: 'string', status: 'string', reason: 'string', initial_state_id: 'string', target_state_id: 'string', steps: 'array', evidence_ids: 'array', limitations: 'array', prerequisites: 'array', recovery_considerations: 'array' }, body, signal)
  for (const step of value.steps as Json[]) document(step, { source_state_id: 'string', target_state_id: 'string', flag_id: 'number', previous_value: 'boolean', new_value: 'boolean', evidence_ids: 'array' }, path)
  for (const key of ['evidence_ids', 'limitations', 'prerequisites', 'recovery_considerations']) if (!(value[key] as Json[]).every(v => typeof v === 'string')) throw new MalformedResponseError(path)
  const statuses = ['observed_complete', 'candidate', 'unreachable', 'unchanged', 'validated', 'validation_failed', 'unresolved']
  if (!statuses.includes(String(value.status))) throw new MalformedResponseError(path)
  if (value.status === 'validated' && value.reason !== 'complete_rerun_passed') throw new MalformedResponseError(path)
  let current = value.initial_state_id
  for (const step of value.steps as EvidenceDocument[]) {
    if (step.source_state_id !== current || step.previous_value === step.new_value || !Number.isSafeInteger(step.flag_id) || Number(step.flag_id) <= 0 || !(step.evidence_ids as Json[]).every(id => typeof id === 'string' && (value.evidence_ids as Json[]).includes(id))) throw new MalformedResponseError(path)
    current = step.target_state_id
  }
  if (value.status !== 'unreachable' && current !== value.target_state_id) throw new MalformedResponseError(path)
  if (value.status === 'validated' && (typeof value.validation_experiment_id !== 'string' || typeof value.candidate_plan_id !== 'string' || !(value.evidence_ids as Json[]).includes(value.validation_experiment_id))) throw new MalformedResponseError(path)
  return value as ReleasePath
}
