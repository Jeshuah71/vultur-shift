import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import * as connectionApi from '../../api/connection'
import { InstanceConnectorPage } from './InstanceConnectorPage'

vi.mock('../../api/connection')

describe('InstanceConnectorPage', () => {
  it('shows connected status once both requests resolve', async () => {
    vi.mocked(connectionApi.getHealth).mockResolvedValue({ status: 'ok' })
    vi.mocked(connectionApi.getConnection).mockResolvedValue({ connected: true, code: 'connected' })

    render(<InstanceConnectorPage />)

    expect(screen.getAllByText(/checking/i).length).toBeGreaterThan(0)

    await waitFor(() => expect(screen.getByText('connected')).toBeInTheDocument())
    expect(screen.getByText('ok')).toBeInTheDocument()
  })

  it('shows a readable error state when the connection check fails to reach the backend', async () => {
    vi.mocked(connectionApi.getHealth).mockResolvedValue({ status: 'ok' })
    vi.mocked(connectionApi.getConnection).mockRejectedValue(new Error('boom'))

    render(<InstanceConnectorPage />)

    await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument())
    expect(screen.getByRole('alert')).toHaveTextContent('An unexpected error occurred.')
  })
})
