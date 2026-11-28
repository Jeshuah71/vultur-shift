import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { buildPreviewGraph } from '../preview/graphBuilder'
import { ConfigurationGraph } from './ConfigurationGraph'

describe('ConfigurationGraph', () => {
  it('renders one node per generated configuration and the status legend', () => {
    const graph = buildPreviewGraph([1, 2])
    render(
      <ConfigurationGraph
        graph={graph}
        selectedStateId={null}
        initialStateId={null}
        targetStateId={null}
        onSelectNode={vi.fn()}
      />,
    )

    expect(document.querySelectorAll('.react-flow__node')).toHaveLength(4)
    expect(screen.getByText(/Possible \(generated, not executed\)/)).toBeInTheDocument()
    expect(screen.getByText(/Observed passing/)).toBeInTheDocument()
    expect(screen.getByText(/Observed failing/)).toBeInTheDocument()
  })

  it('calls onSelectNode with the clicked state id', () => {
    const graph = buildPreviewGraph([1])
    const onSelectNode = vi.fn()
    render(
      <ConfigurationGraph
        graph={graph}
        selectedStateId={null}
        initialStateId={null}
        targetStateId={null}
        onSelectNode={onSelectNode}
      />,
    )

    const [firstNode] = document.querySelectorAll('.react-flow__node')
    fireEvent.click(firstNode!)

    expect(onSelectNode).toHaveBeenCalledTimes(1)
    expect(onSelectNode.mock.calls[0]![0]).toMatch(/^preview-state-/)
  })
})
