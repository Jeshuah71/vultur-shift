import { afterEach, describe, expect, it, vi } from 'vitest'
import { document, intelligence, releasePlan } from './intelligence'
import { MalformedResponseError } from './client'
afterEach(() => vi.unstubAllGlobals())
describe('Intelligence wire boundary', () => {
  it('rejects remote evidence with an unexpected integration claim', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ mode: 'live', live_integration: 'verified' }) }))
    await expect(intelligence('remote-config', { mode: 'string', live_integration: 'string' }, {})).rejects.toThrow(MalformedResponseError)
  })
  it('rejects missing required fields and nonfinite values', () => {
    expect(() => document({}, { tokens: 'array' }, '/test')).toThrow(MalformedResponseError)
    expect(() => document({ count: Infinity }, { count: 'number' }, '/test')).toThrow(MalformedResponseError)
  })
  it('preserves explicit body and cancellation', async () => {
    const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ category: 'failure', tokens: [] }) })
    vi.stubGlobal('fetch', fetch)
    const signal = new AbortController().signal
    await intelligence('failures/group', { tokens: 'array' }, { experiment_ids: ['id'] }, signal)
    expect(fetch).toHaveBeenCalledWith('/api/experiments/failures/group', expect.objectContaining({ method: 'POST', signal, body: '{"experiment_ids":["id"]}' }))
  })
  it('rejects malformed path steps before graph rendering', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plan_id: 'x', status: 'candidate', reason: 'local_passing_edges_only', initial_state_id: 'a', target_state_id: 'b', steps: [null], evidence_ids: [], limitations: [], prerequisites: [], recovery_considerations: [] }) }))
    await expect(releasePlan('shortest-path', {})).rejects.toThrow(MalformedResponseError)
  })
})
