import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it } from 'vitest'
import { Sidebar } from './Sidebar'
afterEach(cleanup)
it('opens the compact menu, closes on navigation and supports Escape focus', async () => {
  const user = userEvent.setup()
  render(<MemoryRouter><Sidebar/></MemoryRouter>)
  const toggle = screen.getByRole('button', { name: 'Modules' })
  await user.click(toggle); expect(toggle).toHaveAttribute('aria-expanded', 'true')
  await user.click(screen.getByRole('link', { name: 'Experiment Lab' }))
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  await user.click(toggle)
  screen.getByRole('link', { name: 'Safety and Recovery' }).focus()
  await user.keyboard('{Escape}')
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  expect(toggle).toHaveFocus()
})
