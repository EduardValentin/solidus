import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Badge } from './Badge.tsx'
import { Button } from './Button.tsx'
import { Dialog } from './Dialog.tsx'
import { Spinner } from './Spinner.tsx'
import { TextField } from './TextField.tsx'

describe('primitives', () => {
  it('Button does not submit a form unless asked', () => {
    render(<Button>Load</Button>)

    expect(screen.getByRole('button', { name: 'Load' })).toHaveAttribute('type', 'button')
  })

  it('TextField is named by its label, also when the label is not shown', async () => {
    const changed = vi.fn()
    render(<TextField label="Search name or ticker" hideLabel type="search" onChange={changed} />)

    await userEvent.type(screen.getByRole('searchbox', { name: 'Search name or ticker' }), 'nik')

    expect(changed).toHaveBeenCalledTimes(3)
  })

  it('Badge says its word and keeps the symbol from screen readers', () => {
    render(
      <Badge tone="fine" symbol="✓">
        Up to date
      </Badge>,
    )

    expect(screen.getByText('✓')).toHaveAttribute('aria-hidden', 'true')
    expect(screen.getByText('Up to date')).toBeVisible()
  })

  it('Spinner announces what is being waited for', () => {
    render(<Spinner label="Loading companies" />)

    expect(screen.getByRole('status')).toHaveTextContent('Loading companies')
  })

  it('Dialog is a native dialog named by its title that closes by its button', async () => {
    const closed = vi.fn()
    render(
      <Dialog open title="Confirm" onClose={closed}>
        Body
      </Dialog>,
    )

    expect(screen.getByRole('dialog', { name: 'Confirm' })).toHaveAttribute('open')
    await userEvent.click(screen.getByRole('button', { name: 'Close' }))

    expect(closed).toHaveBeenCalledOnce()
  })

  it('a Dialog that opens scrolled down to its first control shows its title and focuses it', () => {
    const showModal = HTMLDialogElement.prototype.showModal
    vi.spyOn(HTMLDialogElement.prototype, 'showModal').mockImplementation(function (this: HTMLDialogElement) {
      showModal.call(this)
      this.scrollTop = 300
    })

    render(
      <Dialog open title="12 data gaps" onClose={() => {}}>
        Body
      </Dialog>,
    )

    expect(screen.getByRole('heading', { name: '12 data gaps' })).toHaveFocus()
    expect(screen.getByRole('dialog').scrollTop).toBe(0)
    vi.restoreAllMocks()
  })

  it('a Dialog that needs no scrolling keeps its title out of reach of the initial focus', () => {
    render(
      <Dialog open title="Find a figure" onClose={() => {}}>
        Body
      </Dialog>,
    )

    expect(screen.getByRole('heading', { name: 'Find a figure' })).not.toHaveAttribute('tabindex')
  })
})
