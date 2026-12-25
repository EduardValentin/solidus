import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { openArrange } from './openArrange.tsx'

describe('HiddenPanels', () => {
  it('restores a hidden panel last and focuses it', async () => {
    openArrange()

    await userEvent.click(await screen.findByRole('button', { name: 'Restore balance' }))

    const rows = screen.getAllByRole('listitem')
    expect(rows.at(-1)).toHaveTextContent('5balance')
    const handle = screen.getByRole('button', { name: 'Move balance' })
    expect(handle).toHaveFocus()
    expect(handle).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText('balance restored')).toBeInTheDocument()
    expect(screen.getByText('No panel is hidden.')).toBeVisible()
  })
})
