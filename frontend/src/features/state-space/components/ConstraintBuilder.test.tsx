import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import type { ConstraintSet } from '../../../types/stateSpace'
import type { FlagRef } from '../flagRef'
import { ConstraintBuilder } from './ConstraintBuilder'

const flags: FlagRef[] = [
  { id: 1, name: 'transaction_engine_v2', source: 'manual' },
  { id: 2, name: 'ledger_schema_v2', source: 'manual' },
]

function Harness() {
  const [constraints, setConstraints] = useState<ConstraintSet>({ rules: [] })
  return <ConstraintBuilder flags={flags} constraints={constraints} onChange={setConstraints} />
}

describe('ConstraintBuilder', () => {
  it('adds a forbid rule from checked conditions', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    await user.click(screen.getByLabelText('transaction_engine_v2'))
    await user.type(screen.getByLabelText('Rule id'), 'mutex-1')
    await user.click(screen.getByRole('button', { name: 'Add forbid rule' }))

    expect(await screen.findByText(/forbid transaction_engine_v2=on/)).toBeInTheDocument()
  })

  it('rejects a rule id with invalid characters', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    await user.click(screen.getByLabelText('transaction_engine_v2'))
    await user.type(screen.getByLabelText('Rule id'), 'bad id!')
    await user.click(screen.getByRole('button', { name: 'Add forbid rule' }))

    expect(
      await screen.findByText('Rule id must use only letters, digits, underscore or hyphen.'),
    ).toBeInTheDocument()
  })

  it('requires at least one condition', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    await user.type(screen.getByLabelText('Rule id'), 'empty-rule')
    await user.click(screen.getByRole('button', { name: 'Add forbid rule' }))

    expect(await screen.findByText('A rule needs at least one condition.')).toBeInTheDocument()
  })

  it('rejects a duplicate rule id', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    await user.click(screen.getByLabelText('transaction_engine_v2'))
    await user.type(screen.getByLabelText('Rule id'), 'dup')
    await user.click(screen.getByRole('button', { name: 'Add forbid rule' }))

    await user.click(screen.getByLabelText('ledger_schema_v2'))
    await user.type(screen.getByLabelText('Rule id'), 'dup')
    await user.click(screen.getByRole('button', { name: 'Add forbid rule' }))

    expect(await screen.findByText('Rule ids must be unique.')).toBeInTheDocument()
  })

  it('removes a rule', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    await user.click(screen.getByLabelText('transaction_engine_v2'))
    await user.type(screen.getByLabelText('Rule id'), 'temp')
    await user.click(screen.getByRole('button', { name: 'Add forbid rule' }))
    expect(await screen.findByText(/temp/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Remove rule temp' }))
    expect(screen.queryByText(/forbid transaction_engine_v2/)).not.toBeInTheDocument()
    expect(screen.getByText('No constraints declared — every generated state is feasible.')).toBeInTheDocument()
  })
})
