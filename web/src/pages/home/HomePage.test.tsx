import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { HomePage } from './HomePage.tsx'
import { company, renderWithClient, serve } from '../../testing.tsx'

describe('HomePage', () => {
  it('says the list is loading, then lists the companies', async () => {
    serve(() => [company()])
    renderWithClient(<HomePage />)

    expect(screen.getByRole('status')).toHaveTextContent('Loading companies')
    expect(await screen.findByRole('rowheader', { name: /NKE/ })).toBeVisible()
  })

  it('says why the list failed and tries again', async () => {
    let failing = true
    serve(() => (failing ? new Response('{"error":"the database is down"}', { status: 503 }) : [company()]))
    renderWithClient(<HomePage />)

    expect(await screen.findByRole('alert')).toHaveTextContent('the database is down')
    failing = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('table')).toBeVisible()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('says how to start when there is no company yet', async () => {
    serve(() => [])
    renderWithClient(<HomePage />)

    expect(await screen.findByText('No company yet. Add one below.')).toBeVisible()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('searchbox', { name: 'Search name or ticker' })).not.toBeInTheDocument()
  })
})
