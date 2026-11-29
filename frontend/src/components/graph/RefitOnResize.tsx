import { useEffect, type RefObject } from 'react'
import { getViewportForBounds, useReactFlow } from '@xyflow/react'

/** Keep the complete graph visible when responsive layout changes its canvas. */
export function RefitOnResize({ container }: { container: RefObject<HTMLDivElement | null> }) {
  const { getNodes, getNodesBounds, setViewport } = useReactFlow()
  useEffect(() => {
    const element = container.current
    if (!element) return
    let frame = 0
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => {
        const nodes = getNodes()
        if (!nodes.length || !element.clientWidth || !element.clientHeight) return
        // Use measured canvas dimensions directly: fitView's queued update can
        // retain the previous viewport when controlled nodes have not changed.
        const viewport = getViewportForBounds(getNodesBounds(nodes), element.clientWidth, element.clientHeight, 0.1, 2, 0.15)
        void setViewport(viewport, { duration: 0 })
      })
    })
    observer.observe(element)
    return () => { observer.disconnect(); cancelAnimationFrame(frame) }
  }, [container, getNodes, getNodesBounds, setViewport])
  return null
}
