import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Link, MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../testing.tsx'
import { PageHeading } from './PageHeading.tsx'
import { Shell } from './Shell.tsx'

function renderShell(path = '/') {
  serve(() => ({ runs: [], more: 0 }))
  renderWithClient(
    <MemoryRouter basename="/investing-research" initialEntries={[`/investing-research${path}`]}>
      <Routes>
        <Route element={<Shell />}>
          <Route
            path="/"
            element={
              <>
                <PageHeading title="Companies" />
                <Link to="/other">Elsewhere</Link>
              </>
            }
          />
          <Route path="/other" element={<PageHeading title="Elsewhere" />} />
          <Route path="/companies/:ticker" element={<PageHeading title="NIKE, Inc." />} />
          <Route path="/companies/:ticker/research" element={<PageHeading title="NIKE, Inc. research" />} />
          <Route path="/companies/:ticker/questions" element={<PageHeading title="NIKE, Inc. questions" />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe('Shell', () => {
  it('has a home link, skip link, one main and a labelled navigation', async () => {
    renderShell()
    const user = userEvent.setup()

    expect(screen.getAllByRole('main')).toHaveLength(1)
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Companies' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'Runs' })).toHaveAttribute('href', '/investing-research/runs')
    expect(screen.queryByRole('link', { name: 'Usage' })).toBeNull()

    const wordmark = screen.getByRole('link', { name: 'Solidus' })
    expect(wordmark).toHaveAttribute('href', '/investing-research')
    await user.click(screen.getByRole('link', { name: 'Skip to content' }))
    expect(screen.getByRole('main')).toHaveFocus()
  })

  it('moves focus to the heading when the page changes', async () => {
    renderShell()
    const user = userEvent.setup()
    expect(screen.getByRole('heading', { level: 1, name: 'Companies' })).toHaveFocus()
    expect(document.title).toBe('Companies · Solidus')

    await user.click(screen.getByRole('link', { name: 'Elsewhere' }))

    expect(screen.getByRole('heading', { level: 1, name: 'Elsewhere' })).toHaveFocus()
    expect(document.title).toBe('Elsewhere · Solidus')
  })

  it("links to the company's page only while on it", () => {
    renderShell('/companies/nke')

    const link = screen.getByRole('link', { name: 'NKE' })
    expect(link).toHaveAttribute('href', '/investing-research/companies/NKE')
    expect(link).toHaveAttribute('aria-current', 'page')
  })

  it('holds no company link on the home page', () => {
    renderShell()

    expect(screen.queryByRole('link', { name: 'NKE' })).toBeNull()
  })

  it.each(['research', 'questions'])('marks Research as current on the %s page of a company', (page) => {
    renderShell(`/companies/nke/${page}`)

    expect(screen.getByRole('link', { name: 'Research' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'NKE' })).not.toHaveAttribute('aria-current')
  })
})
