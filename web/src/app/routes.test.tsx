import { screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../testing.tsx'
import { AppRoutes } from './routes.tsx'

describe('AppRoutes', () => {
  it('says an unknown address has no page and links to Companies', () => {
    serve(() => ({ runs: [], more: 0 }))
    renderWithClient(
      <MemoryRouter basename="/investing-research" initialEntries={['/investing-research/nonexistent']}>
        <AppRoutes />
      </MemoryRouter>,
    )

    const main = screen.getByRole('main')
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeVisible()
    expect(within(main).getByRole('heading', { level: 1, name: 'Page not found' })).toHaveFocus()
    expect(main).toHaveTextContent('There is no page at this address.')
    expect(within(main).getByRole('link', { name: 'Companies' })).toHaveAttribute('href', '/investing-research')
  })
})
