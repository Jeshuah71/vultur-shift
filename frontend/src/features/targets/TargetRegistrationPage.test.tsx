import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client'
import * as targetsApi from '../../api/targets'
import { TargetRegistrationPage } from './TargetRegistrationPage'

vi.mock('../../api/targets')

describe('TargetRegistrationPage', () => {
  it('shows the process-local empty state when no targets are registered', async () => {
    vi.mocked(targetsApi.getTargets).mockResolvedValue([])
    render(<TargetRegistrationPage />)

    expect(await screen.findByText(/No targets are registered/)).toBeInTheDocument()
  })

  it('lists registered targets with their reset/observation contracts', async () => {
    vi.mocked(targetsApi.getTargets).mockResolvedValue([
      {
        id: 'abc-123',
        registration: {
          name: 'Vultur Bank Sandbox',
          base_url: 'http://127.0.0.1:8003',
          reset: { path: '/reset', method: 'POST' },
          observation: { path: '/observe', method: 'GET' },
        },
      },
    ])
    render(<TargetRegistrationPage />)

    expect(await screen.findByText('Vultur Bank Sandbox')).toBeInTheDocument()
    expect(screen.getByText('POST /reset')).toBeInTheDocument()
    expect(screen.getByText('GET /observe')).toBeInTheDocument()
  })

  it('registers a new target and refreshes the list', async () => {
    const registered = {
      id: 'new-id',
      registration: {
        name: 'My Target',
        base_url: 'http://127.0.0.1:8003',
        reset: { path: '/reset', method: 'POST' as const },
        observation: { path: '/observe', method: 'GET' as const },
      },
    }
    // The dialog closes and reloads the list from GET /api/targets after a
    // successful registration; the second call must reflect the new target
    // since the component does not optimistically append it itself.
    vi.mocked(targetsApi.getTargets).mockResolvedValueOnce([]).mockResolvedValueOnce([registered])
    vi.mocked(targetsApi.registerTarget).mockResolvedValue(registered)

    const user = userEvent.setup()
    render(<TargetRegistrationPage />)
    await screen.findByText(/No targets are registered/)

    await user.click(screen.getByRole('button', { name: 'Register target' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('Name'), 'My Target')
    await user.click(within(dialog).getByRole('button', { name: 'Register target' }))

    await waitFor(() =>
      expect(targetsApi.registerTarget).toHaveBeenCalledWith({
        name: 'My Target',
        base_url: 'http://127.0.0.1:8003',
        reset: { path: '/reset', method: 'POST' },
        observation: { path: '/observe', method: 'GET' },
      }),
    )
    expect(await screen.findByText('My Target')).toBeInTheDocument()
  })

  it('shows a readable error when registration conflicts with an existing target', async () => {
    vi.mocked(targetsApi.getTargets).mockResolvedValue([])
    vi.mocked(targetsApi.registerTarget).mockRejectedValue(new ApiError(409, 'target_conflict'))

    const user = userEvent.setup()
    render(<TargetRegistrationPage />)
    await screen.findByText(/No targets are registered/)

    await user.click(screen.getByRole('button', { name: 'Register target' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('Name'), 'Conflicting Target')
    await user.click(within(dialog).getByRole('button', { name: 'Register target' }))

    expect(
      await screen.findByText('A different target is already registered for this origin.'),
    ).toBeInTheDocument()
  })
})
