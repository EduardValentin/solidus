import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { openArrange } from './openArrange.tsx'

describe('HiddenPanels', () => {
  it('restores a hidden panel last and focuses it', async () => {
    openArrange()

    await userEvent.click(await screen.findByRole('button', { name: 'Restore balance' }))

    const handles = screen.getAllByRole('button', { name: /^Move .*(?<! up| down)$/ })
    expect(handles).toHaveLength(5)
    expect(handles.at(-1)).toHaveAccessibleName('Move balance')
    const handle = screen.getByRole('button', { name: 'Move balance' })
    expect(handle).toHaveFocus()
    expect(handle).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText('balance restored')).toBeInTheDocument()
    expect(screen.queryByText('Hidden panels')).toBeNull()
  })
})
