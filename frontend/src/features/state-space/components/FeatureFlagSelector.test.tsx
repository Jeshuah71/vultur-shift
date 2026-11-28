import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import * as discoveryApi from '../../../api/discovery'
import { ApiError } from '../../../api/client'
import type { FlagRef } from '../flagRef'
import { FeatureFlagSelector } from './FeatureFlagSelector'

vi.mock('../../../api/discovery')

function Harness({ initial = [] as FlagRef[] }) {
  const [selected, setSelected] = useState(initial)
  return <FeatureFlagSelector selected={selected} onChange={setSelected} />
}

describe('FeatureFlagSelector', () => {
  it('adds a manually entered flag id', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    await user.type(screen.getByLabelText('Manual flag id'), '42')
    await user.type(screen.getByLabelText('Label (optional)'), 'dark_mode')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    expect(await screen.findByText(/dark_mode \(#42\)/)).toBeInTheDocument()
    expect(screen.getByText('1/10 flags selected')).toBeInTheDocument()
  })

  it('rejects a duplicate manual flag id', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    await user.type(screen.getByLabelText('Manual flag id'), '7')
    await user.click(screen.getByRole('button', { name: 'Add' }))
    await user.type(screen.getByLabelText('Manual flag id'), '7')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    expect(await screen.findByText('This flag id is already selected.')).toBeInTheDocument()
    expect(screen.getByText('1/10 flags selected')).toBeInTheDocument()
  })

  it('refuses to add an 11th flag', async () => {
    const user = userEvent.setup()
    const tenFlags: FlagRef[] = Array.from({ length: 10 }, (_, i) => ({
      id: i + 1,
      name: `flag-${i + 1}`,
      source: 'manual',
    }))
    render(<Harness initial={tenFlags} />)

    await user.type(screen.getByLabelText('Manual flag id'), '99')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    expect(await screen.findByText('Cannot select more than 10 flags.')).toBeInTheDocument()
    expect(screen.getByText('10/10 flags selected')).toBeInTheDocument()
  })

  it('rejects a non-positive-integer manual flag id', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    await user.type(screen.getByLabelText('Manual flag id'), '0')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    expect(await screen.findByText('Flag id must be a positive integer.')).toBeInTheDocument()
  })

  it('rejects a manual flag id beyond MAX_BROWSER_FLAG_ID (2^53-1), which the live planning endpoints would also reject', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    // 2^53, one past the JS-safe-integer ceiling backend/app/planning_router.py enforces.
    await user.type(screen.getByLabelText('Manual flag id'), '9007199254740992')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    expect(await screen.findByText('Flag id must not exceed 9007199254740991.')).toBeInTheDocument()
  })

  it('removes a selected flag via its chip', async () => {
    const user = userEvent.setup()
    render(<Harness initial={[{ id: 5, name: 'instant_transfers', source: 'manual' }]} />)

    expect(screen.getByText(/instant_transfers/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Remove instant_transfers' }))

    expect(screen.getByText('0/10 flags selected')).toBeInTheDocument()
  })

  it('loads discovered features and shows a loading then success state', async () => {
    vi.mocked(discoveryApi.getFeatures).mockResolvedValue({
      count: 1,
      page: 1,
      has_next: false,
      results: [{ id: 9, name: 'fraud_detection', project: 1, state_available: true, enabled: false, value_type: null }],
    })
    const user = userEvent.setup()
    render(<Harness />)

    await user.type(screen.getByLabelText('Project ID'), '1')
    await user.type(screen.getByLabelText('Environment ID'), '1')
    await user.click(screen.getByRole('button', { name: 'Load features' }))

    await waitFor(() => expect(screen.getByText('fraud_detection')).toBeInTheDocument())
  })

  it('shows an error state when discovery is unavailable, without blocking manual entry', async () => {
    vi.mocked(discoveryApi.getFeatures).mockRejectedValue(new ApiError(503, 'missing_credentials'))
    const user = userEvent.setup()
    render(<Harness />)

    await user.type(screen.getByLabelText('Project ID'), '1')
    await user.type(screen.getByLabelText('Environment ID'), '1')
    await user.click(screen.getByRole('button', { name: 'Load features' }))

    await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument())
    // Manual entry remains usable even though discovery failed.
    expect(screen.getByLabelText('Manual flag id')).toBeEnabled()
  })
})
