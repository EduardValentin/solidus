import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { openArrange } from '../openArrange.tsx'

const scope = () => screen.findByRole('combobox', { name: 'Apply to' })
const rows = () => screen.getAllByRole('button', { name: /^Move .*(?<! up| down)$/ }).map((row) => row.ariaLabel)

const COMPANY = ['Move Free cash flow', 'Move Revenue', 'Move Returns', 'Move Stores']
const TEMPLATE = ['Move Revenue', 'Move Free cash flow', 'Move Returns', 'Move Balance']

describe('ScopeSelect', () => {
  it("starts the draft from the template's own arrangement", async () => {
    openArrange()
    expect(await scope()).toHaveDisplayValue('This company')
    await screen.findByText('3 companies use Standard.')
    expect(rows()).toEqual(COMPANY)

    await userEvent.selectOptions(await scope(), 'The template')

    await vi.waitFor(() => expect(rows()).toEqual(TEMPLATE))
    expect(await scope()).toHaveFocus()
    expect(screen.getByRole('slider')).toHaveAttribute('aria-valuetext', 'Trend')
    expect(screen.queryByRole('heading', { name: 'Hidden panels' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Reset' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Hide' })).toBeNull()

    await userEvent.selectOptions(await scope(), 'This company')
    expect(rows()).toEqual(COMPANY)
  })

  it('asks before discarding unsaved changes', async () => {
    const { writes } = openArrange()
    await screen.findByText('3 companies use Standard.')
    await userEvent.click(screen.getByRole('button', { name: 'Move Returns up' }))

    await userEvent.selectOptions(await scope(), 'The template')
    const dialog = within(screen.getByRole('dialog', { name: 'Discard the unsaved changes?' }))
    await userEvent.click(dialog.getByRole('button', { name: 'Close' }))
    expect(await scope()).toHaveDisplayValue('This company')
    expect(rows()).toEqual([COMPANY[0], COMPANY[2], COMPANY[1], COMPANY[3]])

    await userEvent.selectOptions(await scope(), 'The template')
    await userEvent.click(screen.getByRole('button', { name: 'Discard the changes' }))
    await vi.waitFor(() => expect(rows()).toEqual(TEMPLATE))
    expect(await scope()).toHaveFocus()

    await userEvent.selectOptions(await scope(), 'This company')
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(rows()).toEqual(COMPANY)
    expect(writes()).toEqual([])
  })

  it('says why the template could not be read, and leaves the way back', async () => {
    openArrange((_method, url) =>
      url.endsWith('/layout-templates/1') ? Response.json({ error: 'no layout template 1' }, { status: 404 }) : undefined,
    )

    await userEvent.selectOptions(await scope(), 'The template')

    expect(await screen.findByRole('alert')).toHaveTextContent('no layout template 1')
    expect(screen.queryByRole('button', { name: /^Save for/ })).toBeNull()
    await userEvent.selectOptions(await scope(), 'This company')
    expect(rows()).toEqual(COMPANY)
  })
})
