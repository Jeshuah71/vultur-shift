import { describe, expect, it, vi, afterEach } from 'vitest'
import { compareExperiments, getCapabilities, getCoverage, getHistory, parseExperiment, runExperiment } from './experiments'
import { MalformedResponseError } from './client'
import { record, uuid } from '../features/experiments/testFixture'
function respond(value: unknown) { vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify(value), { status: 200, headers: { 'Content-Type': 'application/json' } }))) }
afterEach(() => vi.unstubAllGlobals())
describe('experiment contract boundary', () => {
 it('converts wire evidence and preserves uncertain violations and legacy provenance', () => { const parsed = parseExperiment(record); expect(parsed.invariants[0]?.checks[0]?.violations).toBeNull(); expect(parsed.purpose).toBe('original'); expect(parsed.cohort).toBe('Environment defaults') })
 it.each([{ ...record, transitions: [{}] }, { ...record, mode: 'live' }, { ...record, started_at: 'invalid' }, { ...record, invariants: [{ checks: null }] }, { ...record, execution: 'passed' }])('rejects malformed evidence rather than rendering a success', value => { expect(() => parseExperiment(value)).toThrow(MalformedResponseError) })
 it('gets read-only capability and requires actual disabled state', async () => { respond({ mode: 'controlled', live_integration: 'unverified', live_writes: false, enabled: false, scenario_ids: ['bank-schema-first'] }); expect((await getCapabilities()).enabled).toBe(false) })
 it('preserves cursor and cancellation signal in history', async () => { respond({ records: [record], next_after: uuid }); const controller = new AbortController(); const page = await getHistory(uuid, controller.signal); expect(page.nextAfter).toBe(uuid); expect(fetch).toHaveBeenCalledWith(`/api/experiments?limit=20&after=${uuid}`, expect.objectContaining({ signal: controller.signal })) })
 it('sends exact fixed scenario request only when called', async () => { respond(record); await runExperiment('bank-schema-first'); expect(fetch).toHaveBeenCalledWith('/api/experiments', expect.objectContaining({ method: 'POST', body: '{"scenario_id":"bank-schema-first"}' })) })

 it('preserves a blocked execution rather than treating it as malformed or passing', () => { expect(parseExperiment({ ...record, execution: 'blocked', recovery: 'manual_required', application_reset: 'unknown' }).execution).toBe('blocked') })
 it('preserves identity-specific cohort labels', () => { expect(parseExperiment({ ...record, cohort: { kind: 'identity', cohort_id: 'synthetic-a' } }).cohort).toBe('Identity: synthetic-a') })
 it('rejects numeric truthiness in verification fields', () => { expect(() => parseExperiment({ ...record, baseline_verified: 1 })).toThrow(MalformedResponseError) })
 it('sends comparison identifiers and retains incomparable reasons', async () => { respond({ comparison_id: uuid, status: 'incomparable', reasons: ['baseline_unverified'], different_invariant_ids: [], different_http_operation_ids: [], business_diverged: null, http_diverged: null }); const result = await compareExperiments(uuid, uuid); expect(result.status).toBe('incomparable'); expect(result.businessDiverged).toBeNull(); expect(result.reasons).toEqual(['baseline_unverified']) })
 it('retains null percentage for an absent denominator', async () => { respond({ denominator: 0, attempted_edge_ids: [], confirmed_edge_ids: [], passed_edge_ids: [], failed_edge_ids: [], uncertain_edge_ids: [], untested_edge_ids: [], confirmed_percentage: null, experiment_count: 1 }); expect((await getCoverage([uuid])).percentage).toBeNull() })
})
