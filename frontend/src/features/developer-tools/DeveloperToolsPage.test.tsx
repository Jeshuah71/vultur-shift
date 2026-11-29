import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { DeveloperToolsPage } from './DeveloperToolsPage'

describe('Developer Tools', () => {
  it('describes actual passive integrations and verification limits', () => {
    render(<DeveloperToolsPage />)
    expect(screen.getByText('Hosted CI unverified')).toBeInTheDocument()
    expect(screen.getByText('Codex interoperability verified')).toBeInTheDocument()
    expect(screen.getByText(/Other external MCP clients remain unverified/)).toBeInTheDocument()
    expect(screen.getByText(/Invalid arguments were rejected with JSON-RPC -32602/)).toBeInTheDocument()
    expect(screen.getByText(/copying never executes/)).toBeInTheDocument()
  })
  it('copies a command without running it', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })
    render(<DeveloperToolsPage />)
    fireEvent.click(screen.getByRole('button', { name: 'Copy CLI commands' }))
    expect(await screen.findByText('Copied')).toBeInTheDocument()
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining('app.cli history --limit 10'))
  })
  it('provides a manual copy fallback when clipboard fails', async () => {
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: vi.fn().mockRejectedValue(new Error('denied')) } })
    render(<DeveloperToolsPage />)
    fireEvent.click(screen.getByRole('tab', { name: 'MCP server' }))
    fireEvent.click(screen.getByRole('button', { name: 'Copy MCP configuration' }))
    expect(await screen.findByText(/Clipboard unavailable/)).toBeInTheDocument()
  })
})
