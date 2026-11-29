import { afterEach, describe, expect, it, vi } from 'vitest'
import { consistencyAvailable, decodeConsistencyReport, getConsistency, listConsistency, runConsistency } from './consistency'
import { MalformedResponseError } from './client'
import { consistencyFixture } from '../features/consistency/consistency.fixture'

afterEach(() => vi.unstubAllGlobals())
function respond(value: unknown) { const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => value }); vi.stubGlobal('fetch', fetcher); return fetcher }
describe('consistency wire boundary', () => {
  it('converts a complete observed report without losing typed values or evidence', () => {
    const wire = consistencyFixture(); const result = decodeConsistencyReport(wire)
    expect(result.id).toBe(wire.report_id)
    expect(result.evidence.expected[0]?.value).toEqual({ kind: 'integer', value: 2000 })
    expect(result.evidence.timeline[0]?.readings[1]?.cache_hit).toBe(true)
  })
  it.each(['outcome', 'timeline', 'propagation', 'request', 'recovery', 'control_outcome', 'windows', 'scope_fingerprint'])('rejects missing %s', field => {
    const wire = { ...consistencyFixture() } as Record<string, unknown>; delete wire[field]
    expect(() => decodeConsistencyReport(wire)).toThrow(MalformedResponseError)
  })
  it('rejects a boolean disguised as an integer', () => {
    const wire = consistencyFixture(); Object.assign(wire.expected[0]!.value, { value: true })
    expect(() => decodeConsistencyReport(wire)).toThrow(MalformedResponseError)
  })
  it('rejects nonfinite timings', () => {
    const wire = consistencyFixture(); wire.timeline[0]!.after_ack_ms = Infinity
    expect(() => decodeConsistencyReport(wire)).toThrow(MalformedResponseError)
  })
  it('requests paginated immutable history and forwards cancellation', async () => {
    const wire = consistencyFixture(); const fetcher = respond({ records: [wire], next_after: wire.report_id }); const controller = new AbortController()
    const result = await listConsistency(wire.report_id, controller.signal)
    expect(result.nextAfter).toBe(wire.report_id)
    expect(fetcher).toHaveBeenCalledWith(`/api/consistency/experiments?limit=20&after=${wire.report_id}`, expect.objectContaining({ signal: controller.signal, method: 'GET' }))
  })
  it('rejects malformed history instead of simulating evidence', async () => {
    respond({ records: [], next_after: 'bad-id' })
    await expect(listConsistency()).rejects.toThrow(MalformedResponseError)
  })
  it('sends exactly the explicit bounded declaration', async () => {
    const wire = consistencyFixture(); const fetcher = respond(wire)
    await runConsistency(wire.request)
    expect(fetcher).toHaveBeenCalledWith('/api/consistency/experiments', expect.objectContaining({ method: 'POST', body: JSON.stringify(wire.request) }))
  })
  it('refuses invalid request bounds before dispatch', async () => {
    const fetcher = respond({})
    await expect(runConsistency({ ...consistencyFixture().request, poll_ms: 200 })).rejects.toThrow('Invalid consistency declaration')
    expect(fetcher).not.toHaveBeenCalled()
  })
  it('retrieves reports using a bounded UUID selector', async () => {
    const wire = consistencyFixture(); const fetcher = respond(wire)
    await getConsistency(wire.report_id)
    expect(fetcher).toHaveBeenCalledWith(`/api/consistency/experiments/${wire.report_id}`, expect.anything())
    await expect(getConsistency('../capabilities')).rejects.toThrow('Invalid consistency report identifier')
    expect(fetcher).toHaveBeenCalledTimes(1)
  })
  it('recognizes disabled capability without making a run', async () => {
    respond({ enabled: false, live_writes: false, live_integration: 'unverified', mode: 'controlled' })
    expect(await consistencyAvailable()).toBe(false)
  })
})
