import { act, renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { useAsync } from './useAsync'

describe('useAsync', () => {
  it('transitions from loading to success', async () => {
    const fetcher = vi.fn().mockResolvedValue('value')
    const { result } = renderHook(() => useAsync(fetcher, []))

    expect(result.current.status).toBe('loading')
    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(result.current).toMatchObject({ status: 'success', data: 'value' })
  })

  it('transitions to error with a readable message on rejection', async () => {
    const fetcher = vi.fn().mockRejectedValue(new Error('boom'))
    const { result } = renderHook(() => useAsync(fetcher, []))

    await waitFor(() => expect(result.current.status).toBe('error'))
    expect(result.current).toMatchObject({
      status: 'error',
      message: 'An unexpected error occurred.',
    })
  })

  it('re-runs the fetcher when a dependency changes', async () => {
    const fetcher = vi.fn().mockResolvedValue('value')
    let projectId = 1
    const { result, rerender } = renderHook(() => useAsync(fetcher, [projectId]))

    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(fetcher).toHaveBeenCalledTimes(1)

    projectId = 2
    rerender()

    expect(result.current.status).toBe('loading')
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2))
  })

  it('re-runs the fetcher when reload() is called', async () => {
    const fetcher = vi.fn().mockResolvedValue('value')
    const { result } = renderHook(() => useAsync(fetcher, []))

    await waitFor(() => expect(result.current.status).toBe('success'))
    act(() => {
      result.current.reload()
    })

    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2))
    await waitFor(() => expect(result.current.status).toBe('success'))
  })
})
