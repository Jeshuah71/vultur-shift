import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client'
import * as discoveryApi from '../../api/discovery'
import { EnvironmentExplorerPage } from './EnvironmentExplorerPage'

vi.mock('../../api/discovery')

describe('EnvironmentExplorerPage', () => {
  it('drills down from projects to environments to feature states', async () => {
    vi.mocked(discoveryApi.getProjects).mockResolvedValue([
      { id: 1, name: 'Sandbox', organisation: 1 },
    ])
    vi.mocked(discoveryApi.getEnvironments).mockResolvedValue({
      count: 1,
      page: 1,
      has_next: false,
      results: [{ id: 10, name: 'Development', project: 1 }],
    })
    vi.mocked(discoveryApi.getFeatures).mockResolvedValue({
      count: 1,
      page: 1,
      has_next: false,
      results: [
        { id: 100, name: 'dark_mode', project: 1, state_available: true, enabled: true, value_type: null },
      ],
    })

    const user = userEvent.setup()
    render(<EnvironmentExplorerPage />)

    expect(await screen.findByText('Sandbox')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'View environments' }))

    expect(await screen.findByText('Development')).toBeInTheDocument()
    expect(discoveryApi.getEnvironments).toHaveBeenCalledWith(1, 1)

    await user.click(screen.getByRole('button', { name: 'View features' }))

    expect(await screen.findByText('dark_mode')).toBeInTheDocument()
    expect(discoveryApi.getFeatures).toHaveBeenCalledWith(1, 10, 1)
    expect(screen.getByText('Enabled')).toBeInTheDocument()
  })

  it('shows an error state with retry when projects fail to load', async () => {
    vi.mocked(discoveryApi.getProjects).mockRejectedValue(new ApiError(503, 'missing_credentials'))
    render(<EnvironmentExplorerPage />)

    expect(await screen.findByRole('alert')).toHaveTextContent('missing_credentials')
  })

  it('resets the selected environment when a different project is chosen', async () => {
    vi.mocked(discoveryApi.getProjects).mockResolvedValue([
      { id: 1, name: 'Sandbox', organisation: 1 },
      { id: 2, name: 'Production', organisation: 1 },
    ])
    vi.mocked(discoveryApi.getEnvironments).mockImplementation((projectId) =>
      Promise.resolve({
        count: 1,
        page: 1,
        has_next: false,
        results: [{ id: projectId * 100, name: `Env for ${projectId}`, project: projectId }],
      }),
    )
    vi.mocked(discoveryApi.getFeatures).mockResolvedValue({
      count: 0,
      page: 1,
      has_next: false,
      results: [],
    })

    const user = userEvent.setup()
    render(<EnvironmentExplorerPage />)

    await screen.findByText('Sandbox')
    const viewEnvironmentButtons = await screen.findAllByRole('button', { name: 'View environments' })
    await user.click(viewEnvironmentButtons[0]!)
    await screen.findByText('Env for 1')
    await user.click(screen.getByRole('button', { name: 'View features' }))
    await screen.findByText('Feature states')

    await user.click(viewEnvironmentButtons[1]!)
    await screen.findByText('Env for 2')
    // Feature states section should disappear until a new environment is chosen again.
    expect(screen.queryByText('Feature states')).not.toBeInTheDocument()
  })
})
