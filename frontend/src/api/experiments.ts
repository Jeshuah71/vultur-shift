import { MalformedResponseError, request } from './client'

export type ScenarioId = 'bank-schema-first' | 'bank-engine-first'
export interface Capabilities { enabled: boolean; scenarioIds: ScenarioId[] }
export interface Transition { stepId: string; sequence: number; source: string; target: string; flagId: number; previous: boolean; next: boolean; status: 'attempted' | 'confirmed' | 'uncertain'; observation: 'passed' | 'failed' | 'unknown' }
export interface Check { id: string; outcome: 'passed' | 'violated' | 'unevaluable'; code: string; checked: number; violations: number | null }
export interface Invariant { id: string; outcome: Check['outcome']; checks: Check[] }
export interface HttpResult { id: string; sequence: number; status: string; code: string; statusCode: number | null; duration: number; failedIds: string[] }
export interface Experiment { id: string; scenario: string; startedAt: string; completedAt: string; initialState: string; finalState: string | null; execution: string; code: string; recovery: string; reset: string; cohort: string; purpose: string; sourceId: string | null; baselineVerified: boolean; finalVerified: boolean; transitions: Transition[]; invariants: Invariant[]; http: HttpResult[]; chronology: { sequence: number; kind: string; stepId: string | null; elapsed: number }[] }
export interface ExperimentPage { records: Experiment[]; nextAfter: string | null }
export interface Comparison { id: string; status: 'observed_divergence' | 'no_observed_divergence' | 'incomparable'; reasons: string[]; invariantIds: string[]; httpIds: string[]; businessDiverged: boolean | null; httpDiverged: boolean | null }
export interface Coverage { denominator: number; attempted: string[]; confirmed: string[]; passed: string[]; failed: string[]; uncertain: string[]; untested: string[]; percentage: number | null; experimentCount: number }
const path = '/api/experiments'
function bad(): never { throw new MalformedResponseError(path) }
function obj(v: unknown): Record<string, unknown> { if (!v || typeof v !== 'object' || Array.isArray(v)) return bad(); return v as Record<string, unknown> }
function str(v: unknown): string { return typeof v === 'string' && v.length <= 256 ? v : bad() }
function num(v: unknown): number { return typeof v === 'number' && Number.isFinite(v) && v >= 0 ? v : bad() }
function bool(v: unknown): boolean { return typeof v === 'boolean' ? v : bad() }
function nullable<T>(v: unknown, parse: (v: unknown) => T): T | null { return v === null ? null : parse(v) }
function arr<T>(v: unknown, parse: (v: unknown) => T, max = 10240): T[] { return Array.isArray(v) && v.length <= max ? v.map(parse) : bad() }
function one<T extends string>(v: unknown, choices: readonly T[]): T { return choices.includes(v as T) ? v as T : bad() }
const uuid = (v: unknown) => { const s = str(v); return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(s) ? s : bad() }
const state = (v: unknown) => { const s = str(v); return /^state-v1-[0-9a-f]{64}$/.test(s) ? s : bad() }
export function parseExperiment(value: unknown): Experiment {
  const v = obj(value)
  if (v.schema_version !== 'experiment-v1' || v.mode !== 'controlled' || v.live_integration !== 'unverified') bad()
  const cohort = obj(v.cohort)
  const outcome = (x: unknown) => one(x, ['passed', 'violated', 'unevaluable'] as const)
  const startedAt = str(v.started_at), completedAt = str(v.completed_at)
  if (!Number.isFinite(Date.parse(startedAt)) || !Number.isFinite(Date.parse(completedAt))) bad()
  const result: Experiment = { id: uuid(v.experiment_id), scenario: str(v.scenario_id), startedAt, completedAt, initialState: state(v.initial_state_id), finalState: nullable(v.final_state_id, state), execution: one(v.execution, ['completed', 'failed', 'blocked', 'unknown', 'cancelled']), code: str(v.code), recovery: one(v.recovery, ['not_required', 'pending', 'verified', 'blocked', 'manual_required', 'incomplete']), reset: one(v.application_reset, ['not_performed', 'verified', 'failed', 'unknown']), cohort: cohort.kind === 'environment' ? 'Environment defaults' : cohort.kind === 'identity' ? `Identity: ${str(cohort.cohort_id)}` : bad(), purpose: v.purpose === undefined ? 'original' : one(v.purpose, ['original', 'replay', 'minimization', 'path_validation']), sourceId: v.source_experiment_id === undefined ? null : nullable(v.source_experiment_id, uuid), baselineVerified: bool(v.baseline_verified), finalVerified: bool(v.final_configuration_verified),
    transitions: arr(v.transitions, x => { const t = obj(x); return { stepId: str(t.step_id), sequence: num(t.sequence), source: state(t.source_state_id), target: state(t.target_state_id), flagId: num(t.flag_id), previous: bool(t.previous_value), next: bool(t.new_value), status: one(t.status, ['attempted', 'confirmed', 'uncertain']), observation: one(t.observation, ['passed', 'failed', 'unknown']) } }, 64),
    invariants: arr(v.invariants, x => { const i = obj(x); return { id: str(i.invariant_id), outcome: outcome(i.outcome), checks: arr(i.checks, x => { const c = obj(x); return { id: str(c.check_id), outcome: outcome(c.outcome), code: str(c.code), checked: num(c.checked_items), violations: nullable(c.violations, num) } }, 32) } }, 16),
    http: arr(v.http_results, x => { const h = obj(x); return { id: str(h.operation_id), sequence: num(h.sequence), status: str(h.status), code: str(h.code), statusCode: nullable(h.status_code, num), duration: num(h.duration_seconds), failedIds: arr(h.failed_assertion_ids, str, 32) } }, 32),
    chronology: arr(v.chronology, x => { const c = obj(x); return { sequence: num(c.sequence), kind: str(c.kind), stepId: nullable(c.step_id, str), elapsed: num(c.elapsed_seconds) } }, 128),
  }
  if (Date.parse(completedAt) < Date.parse(startedAt)) bad()
  if (result.transitions.some(t => t.source === t.target || t.previous === t.next || (t.status !== 'confirmed' && t.observation !== 'unknown'))) bad()
  if (result.chronology.some((c, index) => c.sequence !== index + 1 || (index > 0 && c.elapsed < result.chronology[index - 1]!.elapsed))) bad()
  if (result.invariants.some(i => i.checks.some(c => c.outcome === 'unevaluable' ? c.violations !== null : c.violations === null || c.violations > c.checked || (c.outcome === 'passed' ? c.violations !== 0 : c.violations === 0)))) bad()
  return result
}
export async function getCapabilities(signal?: AbortSignal): Promise<Capabilities> { const v = obj(await request<unknown>(`${path}/capabilities`, { signal })); if(v.mode !== 'controlled' || v.live_writes !== false || v.live_integration !== 'unverified') bad(); return { enabled: bool(v.enabled), scenarioIds: arr(v.scenario_ids, x => one(x, ['bank-schema-first', 'bank-engine-first']), 2) } }
export async function getHistory(after?: string, signal?: AbortSignal): Promise<ExperimentPage> { const v = obj(await request<unknown>(path, { query: { limit: 20, after }, signal })); return { records: arr(v.records, parseExperiment, 50), nextAfter: nullable(v.next_after, uuid) } }
export async function getExperiment(id: string, signal?: AbortSignal) { return parseExperiment(await request<unknown>(`${path}/${uuid(id)}`, { signal })) }
export async function runExperiment(scenarioId: ScenarioId, signal?: AbortSignal) { return parseExperiment(await request<unknown>(path, { method: 'POST', body: { scenario_id: scenarioId }, signal })) }
export async function compareExperiments(left: string, right: string, signal?: AbortSignal): Promise<Comparison> { const v = obj(await request<unknown>(`${path}/compare`, { method: 'POST', body: { left_id: uuid(left), right_id: uuid(right) }, signal })); return { id: uuid(v.comparison_id), status: one(v.status, ['observed_divergence', 'no_observed_divergence', 'incomparable']), reasons: arr(v.reasons, str, 18), invariantIds: arr(v.different_invariant_ids, str, 16), httpIds: arr(v.different_http_operation_ids, str, 32), businessDiverged: nullable(v.business_diverged, bool), httpDiverged: nullable(v.http_diverged, bool) } }
export async function getCoverage(ids: string[], signal?: AbortSignal): Promise<Coverage> { const v = obj(await request<unknown>(`${path}/coverage`, { method: 'POST', body: { experiment_ids: ids.map(uuid) }, signal })); return { denominator: num(v.denominator), attempted: arr(v.attempted_edge_ids, str), confirmed: arr(v.confirmed_edge_ids, str), passed: arr(v.passed_edge_ids, str), failed: arr(v.failed_edge_ids, str), uncertain: arr(v.uncertain_edge_ids, str), untested: arr(v.untested_edge_ids, str), percentage: nullable(v.confirmed_percentage, num), experimentCount: num(v.experiment_count) } }
