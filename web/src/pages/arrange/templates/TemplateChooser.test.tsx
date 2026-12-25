import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { openArrange } from '../openArrange.tsx'
import { layout, retailLayout, untouchedLayout } from '../testing.ts'

const chooser = () => screen.findByRole('combobox', { name: 'Template' })
const row = (title: string) => screen.queryByRole('button', { name: `Move ${title}` })

function open(first = layout()) {
  let page = first
  return openArrange((method, url) => {
    if (method === 'PUT' && url.endsWith('/layout-template')) return (page = retailLayout())
    return url.includes('/layout?') ? page : undefined
  })
}

describe('TemplateChooser', () => {
  it('chooses a template and reads the layout again', async () => {
    const { writes } = open(untouchedLayout())
    expect(await chooser()).toHaveDisplayValue('Standard')
    await screen.findByText('3 companies use Standard.')
    expect(screen.getByRole('link', { name: 'Manage templates' })).toHaveAttribute(
      'href',
      '/layout-templates?company=NKE',
    )

    await userEvent.selectOptions(await chooser(), 'Retail')

    await vi.waitFor(() => expect(row('Inventory')).toBeVisible())
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(row('Stores')).toBeVisible()
    expect(row('Revenue')).toBeNull()
    expect(await chooser()).toHaveDisplayValue('Retail')
    expect(await chooser()).toHaveFocus()
    expect(screen.getByText('NKE now uses Retail.')).toBeInTheDocument()
    expect(writes()).toEqual([['PUT', '/companies/NKE/layout-template', { template_id: 2 }]])
  })

  it('asks before dropping overrides', async () => {
    const { writes } = open()
    await screen.findByText('3 companies use Standard.')

    await userEvent.selectOptions(await chooser(), 'Retail')
    const dialog = within(screen.getByRole('dialog', { name: 'Use Retail for NKE?' }))
    expect(dialog.getByText(/^What NKE changed in Standard/)).toBeVisible()
    expect(dialog.queryByText(/unsaved/)).toBeNull()
    await userEvent.click(dialog.getByRole('button', { name: 'Close' }))
    expect(await chooser()).toHaveDisplayValue('Standard')
    expect(await chooser()).toHaveFocus()
    expect(writes()).toEqual([])

    await userEvent.selectOptions(await chooser(), 'Retail')
    await userEvent.click(screen.getByRole('button', { name: 'Use Retail' }))
    await vi.waitFor(() => expect(row('Inventory')).toBeVisible())
    expect(writes()).toHaveLength(1)
  })

  it('asks before discarding unsaved changes', async () => {
    const { writes } = open(untouchedLayout())
    await screen.findByText('3 companies use Standard.')
    await userEvent.click(screen.getByRole('button', { name: 'Move Returns up' }))

    await userEvent.selectOptions(await chooser(), 'Retail')

    const dialog = within(screen.getByRole('dialog', { name: 'Use Retail for NKE?' }))
    expect(dialog.getByText('The unsaved changes on this page are discarded.')).toBeVisible()
    expect(dialog.queryByText(/^What NKE changed/)).toBeNull()
    expect(writes()).toEqual([])
  })

  it('says why a template could not be chosen', async () => {
    openArrange((method, url) => {
      if (method === 'PUT') return Response.json({ error: 'no layout template 2' }, { status: 404 })
      return url.includes('/layout?') ? untouchedLayout() : undefined
    })
    await screen.findByText('3 companies use Standard.')

    await userEvent.selectOptions(await chooser(), 'Retail')

    expect(await screen.findByRole('alert')).toHaveTextContent('no layout template 2')
    expect(await chooser()).toHaveDisplayValue('Standard')
  })
})
