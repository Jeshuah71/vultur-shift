import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client'
import * as compatibilityApi from '../../api/compatibility'
import * as targetsApi from '../../api/targets'
import { CompatibilityCheckPage } from './CompatibilityCheckPage'

vi.mock('../../api/compatibility')
vi.mock('../../api/targets')

describe('CompatibilityCheckPage', () => {
  it('runs a check and renders the capability table with real result statuses', async () => {
    vi.mocked(targetsApi.getTargets).mockResolvedValue([])
    vi.mocked(compatibilityApi.getCompatibility).mockResolvedValue({
      scope: 'read_only_discovery',
      project_id: 1,
      environment_id: 1,
      target_id: null,
      read_status: 'verified',
      version: { value: null, status: 'untested', reason: 'no_verified_version_contract' },
      capabilities: [
        { capability: 'connection', status: 'verified', reason: 'read_succeeded' },
        { capability: 'target_registration', status: 'untested', reason: 'target_not_selected' },
      ],
    })

    const user = userEvent.setup()
    render(<CompatibilityCheckPage />)

    await user.type(screen.getByLabelText('Project ID'), '1')
    await user.type(screen.getByLabelText('Environment ID'), '1')
    await user.click(screen.getByRole('button', { name: 'Run check' }))

    await waitFor(() =>
      expect(compatibilityApi.getCompatibility).toHaveBeenCalledWith(1, 1, undefined),
    )
    expect(await screen.findByText('read_succeeded')).toBeInTheDocument()
    expect(screen.getAllByText('verified').length).toBeGreaterThan(0)
    expect(screen.getByText('no_verified_version_contract')).toBeInTheDocument()
  })

  it('passes the selected target id as the third argument', async () => {
    vi.mocked(targetsApi.getTargets).mockResolvedValue([
      {
        id: 'target-uuid',
        registration: {
          name: 'Vultur Bank Sandbox',
          base_url: 'http://127.0.0.1:8003',
          reset: { path: '/reset', method: 'POST' },
          observation: { path: '/observe', method: 'GET' },
        },
      },
    ])
    vi.mocked(compatibilityApi.getCompatibility).mockResolvedValue({
      scope: 'read_only_discovery',
      project_id: 1,
      environment_id: 1,
      target_id: 'target-uuid',
      read_status: 'verified',
      version: { value: null, status: 'untested', reason: 'no_verified_version_contract' },
      capabilities: [],
    })

    const user = userEvent.setup()
    render(<CompatibilityCheckPage />)

    await screen.findByText('Vultur Bank Sandbox')
    await user.selectOptions(screen.getByLabelText('Target (optional)'), 'target-uuid')
    await user.type(screen.getByLabelText('Project ID'), '1')
    await user.type(screen.getByLabelText('Environment ID'), '1')
    await user.click(screen.getByRole('button', { name: 'Run check' }))

    await waitFor(() =>
      expect(compatibilityApi.getCompatibility).toHaveBeenCalledWith(1, 1, 'target-uuid'),
    )
  })

  it('shows a readable error when the check fails', async () => {
    vi.mocked(targetsApi.getTargets).mockResolvedValue([])
    vi.mocked(compatibilityApi.getCompatibility).mockRejectedValue(new ApiError(503, 'invalid_configuration'))

    const user = userEvent.setup()
    render(<CompatibilityCheckPage />)

    await user.type(screen.getByLabelText('Project ID'), '1')
    await user.type(screen.getByLabelText('Environment ID'), '1')
    await user.click(screen.getByRole('button', { name: 'Run check' }))

    expect(await screen.findByText('Backend reported "invalid_configuration".')).toBeInTheDocument()
  })
})
