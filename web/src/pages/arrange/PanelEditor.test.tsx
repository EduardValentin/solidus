import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { PanelEditor } from './PanelEditor.tsx'
import { layout } from './testing.ts'
import type { DraftPanel } from './useArrangementDraft.ts'

const panel = (changes: Partial<DraftPanel> = {}): DraftPanel => ({
  id: 1,
  title: 'Revenue',
  level: 'trend',
  tab: 'overview',
  own: false,
  ...changes,
})

function edit(changes: Partial<DraftPanel> = {}, removal?: string) {
  const actions = { onRename: vi.fn(), onLevel: vi.fn(), onTab: vi.fn(), onHide: vi.fn(), onDelete: vi.fn() }
  render(<PanelEditor panel={panel(changes)} tabs={layout().tabs} removal={removal} {...actions} />)
  return actions
}

const field = () => screen.getByRole('textbox', { name: 'Title' })

describe('PanelEditor', () => {
  it('renames the selected panel', async () => {
    const { onRename } = edit()
    await userEvent.clear(field())
    await userEvent.type(field(), '  Sales  {Enter}')
    expect(onRename).toHaveBeenLastCalledWith('Sales')
    expect(field()).toHaveValue('Sales')

    await userEvent.clear(field())
    await userEvent.type(field(), 'Turnover')
    await userEvent.click(screen.getByRole('button', { name: 'Rename' }))
    expect(onRename).toHaveBeenLastCalledWith('Turnover')
  })

  it('ignores an empty title and puts the old one back', async () => {
    const { onRename } = edit()

    await userEvent.clear(field())
    await userEvent.type(field(), '   {Enter}')

    expect(onRename).not.toHaveBeenCalled()
    expect(field()).toHaveValue('Revenue')
  })

  it('moves the panel to another tab', async () => {
    const { onTab } = edit()

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Move to subject' }), 'Sales mix')

    expect(onTab).toHaveBeenCalledWith('sales-mix')
  })

  it('changes its level', async () => {
    const { onLevel } = edit({ type: 'table' })

    await userEvent.click(screen.getByRole('radio', { name: 'All data' }))

    expect(onLevel).toHaveBeenCalledWith('all_data')
  })

  it('keeps detail controls off multi-series charts', () => {
    edit({ type: 'bar_line' })
    expect(screen.queryByRole('radio')).toBeNull()
  })

  it("hides a template's panel", async () => {
    const { onHide } = edit()
    expect(screen.queryByRole('button', { name: 'Delete' })).toBeNull()

    await userEvent.click(screen.getByRole('button', { name: 'Hide' }))

    expect(onHide).toHaveBeenCalled()
  })

  it('says what a deletion does before it deletes', async () => {
    const { onDelete } = edit({ own: true }, 'It leaves the page.')
    expect(screen.queryByRole('button', { name: 'Hide' })).toBeNull()

    await userEvent.click(screen.getByRole('button', { name: 'Delete' }))
    expect(screen.getByRole('dialog', { name: 'Delete Revenue?' })).toHaveTextContent('It leaves the page.')
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(onDelete).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Delete' }))
    await userEvent.click(screen.getByRole('button', { name: 'Delete the panel' }))
    expect(onDelete).toHaveBeenCalled()
  })
})
