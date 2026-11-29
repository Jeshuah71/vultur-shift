import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RefitOnResize } from './RefitOnResize'

const hooks = vi.hoisted(() => ({ setViewport: vi.fn(), getNodes: vi.fn(() => [{ id: 'a' }]) }))
vi.mock('@xyflow/react', () => ({
  useReactFlow: () => ({ setViewport: hooks.setViewport, getNodes: hooks.getNodes, getNodesBounds: () => ({ x: 0, y: 0, width: 150, height: 40 }) }),
  getViewportForBounds: () => ({ x: 10, y: 10, zoom: 1 }),
}))
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.clearAllMocks() })

describe('Responsive graph viewport', () => {
  it('refits after canvas resize and disconnects when unmounted', () => {
    let resized: () => void = () => {}
    let frame: FrameRequestCallback = () => {}
    const disconnect = vi.fn()
    vi.stubGlobal('ResizeObserver', class {
      constructor(callback: () => void) { resized = callback }
      observe = vi.fn()
      disconnect = disconnect
    })
    vi.stubGlobal('requestAnimationFrame', vi.fn((callback: FrameRequestCallback) => { frame = callback; return 1 }))
    vi.stubGlobal('cancelAnimationFrame', vi.fn())
    const canvas = document.createElement('div')
    Object.defineProperties(canvas, { clientWidth: { value: 390 }, clientHeight: { value: 480 } })
    const view = render(<RefitOnResize container={{ current: canvas }} />)
    act(() => { resized(); frame(0) })
    expect(hooks.setViewport).toHaveBeenCalledWith({ x: 10, y: 10, zoom: 1 }, { duration: 0 })
    view.unmount()
    expect(disconnect).toHaveBeenCalledOnce()
    expect(cancelAnimationFrame).toHaveBeenCalledWith(1)
  })
  it('ignores an absent canvas during mount', () => {
    const observer = vi.fn()
    vi.stubGlobal('ResizeObserver', observer)
    render(<RefitOnResize container={{ current: null }} />)
    expect(observer).not.toHaveBeenCalled()
    expect(hooks.setViewport).not.toHaveBeenCalled()
  })
})
