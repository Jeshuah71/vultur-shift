import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, NetworkError, request } from './client'

describe('request', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('returns the parsed JSON body on success', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: 'ok' }), { status: 200 }),
    )
    vi.stubGlobal('fetch', fetchMock)

    const result = await request<{ status: string }>('/health')

    expect(result).toEqual({ status: 'ok' })
    expect(fetchMock).toHaveBeenCalledWith('/health', expect.objectContaining({ method: 'GET' }))
  })

  it('appends query parameters and skips undefined values', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)

    await request('/api/environments', { query: { project_id: 1, page: undefined } })

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/environments?project_id=1',
      expect.anything(),
    )
  })

  it('throws ApiError with the backend detail code on a non-2xx response', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'target_conflict' }), { status: 409 }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(request('/api/targets')).rejects.toMatchObject(
      new ApiError(409, 'target_conflict'),
    )
  })

  it('throws ApiError with a fallback code when the error body is not JSON', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('not json', { status: 500 }))
    vi.stubGlobal('fetch', fetchMock)

    const error = await request('/api/targets').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).code).toBe('unknown_error')
  })

  it('wraps a thrown fetch failure in NetworkError', async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'))
    vi.stubGlobal('fetch', fetchMock)

    await expect(request('/health')).rejects.toBeInstanceOf(NetworkError)
  })

  it('sends a JSON body and Content-Type header for POST requests', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)

    await request('/api/targets', { method: 'POST', body: { name: 'bank' } })

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/targets',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ name: 'bank' }),
        headers: { 'Content-Type': 'application/json' },
      }),
    )
  })
})
