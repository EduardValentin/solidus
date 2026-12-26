import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { openArrange } from '../openArrange.tsx'
import { layout, retail, retailLayout } from '../testing.ts'

const NOT_COPIED = [{ key: 'stores', title: 'Stores', reason: 'Stores shows kpi stores_opened, which only NKE has' }]

function open(save: () => unknown = () => ({ ...retail(), not_copied: NOT_COPIED })) {
  let page = layout()
  return openArrange((method, url) => {
    if (method === 'POST') return save()
    if (method === 'PUT') return (page = retailLayout())
    return url.includes('/layout?') ? page : undefined
  })
}

async function openDialog() {
  await userEvent.click(await screen.findByRole('button', { name: 'Save this page as a template' }))
  return within(screen.getByRole('dialog', { name: 'Save this page as a template' }))
}

describe('SaveAsTemplateDialog', () => {
  it('says every panel is saved when none is hidden', async () => {
    openArrange((method, url) => {
      if (method === 'POST') return { ...retail(), not_copied: [] }
      return url.includes('/layout?') ? { ...layout(), hidden: [] } : undefined
    })
    const dialog = await openDialog()

    await userEvent.type(dialog.getByRole('textbox', { name: 'Name' }), 'Retail{Enter}')

    expect(await dialog.findByText('Retail was saved with every panel of the page.')).toBeVisible()
    expect(dialog.queryByText(/hidden panel/)).toBeNull()
  })

  it('lists the panels that were not copied', async () => {
    const { writes } = open()
    const dialog = await openDialog()

    await userEvent.type(dialog.getByRole('textbox', { name: 'Name' }), 'Retail{Enter}')

    const saved = await dialog.findByText('Retail was saved. 1 panel was not copied:')
    expect(saved).toHaveFocus()
    expect(dialog.getByRole('listitem')).toHaveTextContent(NOT_COPIED[0].reason)
    expect(writes()).toEqual([['POST', '/companies/NKE/layout/save-as-template', { name: 'Retail' }]])

    await userEvent.click(dialog.getByRole('button', { name: 'Use this template for NKE' }))
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Move Inventory' })).toBeVisible())
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getByRole('button', { name: 'Save this page as a template' })).toHaveFocus()
    expect(writes().at(-1)).toEqual(['PUT', '/companies/NKE/layout-template', { template_id: 2 }])
  })

  it('says that the hidden panel is left out, before and after saving', async () => {
    open(() => ({ ...retail(), not_copied: [] }))
    const dialog = await openDialog()
    expect(dialog.getByText('1 hidden panel is left out of the template. To include it, restore it and press Done first.')).toBeVisible()

    await userEvent.type(dialog.getByRole('textbox', { name: 'Name' }), 'Retail{Enter}')

    expect(await dialog.findByText('Retail was saved with every panel the page shows.')).toHaveFocus()
    expect(dialog.getByText('1 hidden panel was left out.')).toBeVisible()
  })

  it('keeps the template of the company when it is closed', async () => {
    const { writes } = open(() => ({ ...retail(), not_copied: [] }))
    const dialog = await openDialog()

    await userEvent.type(dialog.getByRole('textbox', { name: 'Name' }), 'Retail{Enter}')
    await dialog.findByText('Retail was saved with every panel the page shows.')
    await userEvent.click(dialog.getByRole('button', { name: 'Close' }))

    expect(writes()).toHaveLength(1)
    expect(screen.getByRole('combobox', { name: 'Template' })).toHaveDisplayValue('Standard')
  })

  it('says that unsaved changes are left out, and discarded by the new template', async () => {
    open()
    await userEvent.click(await screen.findByRole('button', { name: 'Move Returns up' }))
    const dialog = await openDialog()

    expect(dialog.getByText(/^The unsaved changes are not in the template/)).toBeVisible()
    await userEvent.type(dialog.getByRole('textbox', { name: 'Name' }), 'Retail{Enter}')
    await dialog.findByRole('button', { name: 'Use this template for NKE' })
    expect(dialog.getByText('Using it discards the unsaved changes on this page.')).toBeVisible()
  })

  it('says the count is of the saved page while there are unsaved changes', async () => {
    open(() => ({ ...retail(), not_copied: [] }))
    await userEvent.click(await screen.findByRole('button', { name: 'Move Returns up' }))
    const dialog = await openDialog()

    expect(dialog.getByText('The saved page hides 1 panel, which is left out of the template.')).toBeVisible()
    await userEvent.type(dialog.getByRole('textbox', { name: 'Name' }), 'Retail{Enter}')

    expect(await dialog.findByText('The saved page hid 1 panel, which was left out.')).toBeVisible()
  })

  it("shows the service's refusal for a name that exists", async () => {
    const reason = 'a layout template named Retail exists; choose another name'
    open(() => Response.json({ error: 'the template was refused', reasons: [reason] }, { status: 422 }))
    const dialog = await openDialog()

    await userEvent.type(dialog.getByRole('textbox', { name: 'Name' }), 'Retail{Enter}')

    expect(await dialog.findByRole('alert')).toHaveTextContent(reason)
    expect(dialog.getByRole('textbox', { name: 'Name' })).toHaveValue('Retail')
    expect(dialog.queryByRole('button', { name: 'Use this template for NKE' })).toBeNull()
  })
})
