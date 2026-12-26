import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Button } from './Button.tsx'
import { Field } from './Field.tsx'
import { Skeleton } from './State.tsx'
import { Status } from './Status.tsx'

describe('primitives', () => {
  it('Button does not submit a form unless asked', () => {
    render(<Button>Load</Button>)

    expect(screen.getByRole('button', { name: 'Load' })).toHaveAttribute('type', 'button')
  })

  it('Field is named by its label, also when the label is not shown', async () => {
    const changed = vi.fn()
    render(<Field label="Search name or ticker" hideLabel type="search" onChange={changed} />)

    await userEvent.type(screen.getByRole('searchbox', { name: 'Search name or ticker' }), 'nik')

    expect(changed).toHaveBeenCalledTimes(3)
  })

  it('Status says its word and keeps the symbol from screen readers', () => {
    const { container } = render(<Status status="fine" label="Up to date" />)
    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
    expect(screen.getByText('Up to date')).toBeVisible()
  })

  it('Skeleton announces what is being waited for', () => {
    render(<Skeleton label="Loading companies" />)

    expect(screen.getByRole('status')).toHaveTextContent('Loading companies')
  })
})
