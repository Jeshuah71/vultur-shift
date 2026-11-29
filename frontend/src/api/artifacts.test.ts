import { afterEach, describe, expect, it, vi } from 'vitest'
import { getArtifacts } from './artifacts'
import { MalformedResponseError } from './client'
const id = '11111111-1111-4111-8111-111111111111'
afterEach(() => vi.unstubAllGlobals())
describe('Persisted artifact index wire boundary', () => {
  it('converts the bounded index and preserves cursor/cancellation', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ kind: 'replay', identifiers: [id], next_after: id })))
    vi.stubGlobal('fetch', fetcher)
    const controller = new AbortController()
    expect(await getArtifacts('replay', id, controller.signal)).toEqual({ ids: [id], nextAfter: id })
    expect(fetcher).toHaveBeenCalledWith(expect.stringContaining('kind=replay&limit=20&after='), expect.objectContaining({ signal: controller.signal }))
  })
  it.each([
    { kind: 'release_plan', identifiers: [id], next_after: null },
    { kind: 'replay', identifiers: ['bad-id'], next_after: null },
    { kind: 'replay', identifiers: Array(21).fill(id), next_after: null },
    { kind: 'replay', identifiers: [id], next_after: 'bad-cursor' },
  ])('rejects malformed or mismatched wire data', async value => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify(value))))
    await expect(getArtifacts('replay')).rejects.toBeInstanceOf(MalformedResponseError)
  })
})
