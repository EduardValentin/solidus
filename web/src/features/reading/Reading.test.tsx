import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'

import type { Edit } from '../../api/notebook.ts'
import { renderWithRouter, serve } from '../../testing.tsx'
import { Notebook, NotebookButton } from './Notebook.tsx'
import { Reading } from './Reading.tsx'
import { original } from './revisions.ts'
import { readers } from './selection.ts'

function show(result: string) {
  const edits: Edit[] = []
  const agents: string[] = []
  serve((method, url, body) => {
    if (url.includes('/research/item')) return { state: 'passed', text: base.text }
    if (url.endsWith('/notebook')) {
      if (method === 'GET') return { edits }
      edits.push(JSON.parse(body!).change)
      return { revision: edits.length }
    }
    if (method === 'POST' && url.endsWith('/runs')) agents.push(JSON.parse(body!).request.agent)
    return { id: 8, company: 'ALFA', status: 'completed', result }
  })
  const base = original('section:business', 'Business', 'Sales were $2 million.\n\nCosts fell.')
  renderWithRouter(<Notebook ticker="ALFA"><NotebookButton /><Reading ticker="ALFA" base={base} /></Notebook>)
  return { edits, agents }
}

const click = async (name: string) => userEvent.click(await screen.findByRole('button', { name }))

it('requires approval before changing a paragraph and restores the original', async () => {
  const { edits, agents } = show('Sales reached $2 million.')
  await userEvent.click((await screen.findAllByRole('button', { name: 'Edit paragraph' }))[0])
  await click('Summarise')
  await click('Preview revision')
  await screen.findByText('Sales reached $2 million.')
  expect(edits).toHaveLength(0)
  await click('Accept')
  await click('Personal revision')
  await click('Restore original')
  await waitFor(() => expect(edits).toHaveLength(2))
  expect(agents).toEqual(['prose-editor'])
  expect(edits[0].copies[0].text).toBe('Sales reached $2 million.\n\nCosts fell.')
  expect(edits[1].copies[0].text).toBe('Sales were $2 million.\n\nCosts fell.')
})

it('rejects invented figures from an elaboration', async () => {
  const { edits, agents } = show('Sales were $3 million.')
  await click('Edit section')
  await click('Elaborate')
  await click('Preview revision')
  expect(await screen.findByRole('alert')).toHaveTextContent('Figures, units or sources changed')
  expect(screen.queryByRole('button', { name: 'Accept' })).toBeNull()
  expect(agents).toEqual(['research-editor'])
  expect(edits).toHaveLength(0)
})

it('saves a personal note with its source without starting an agent', async () => {
  const { edits, agents } = show('')
  await click('Edit section')
  await userEvent.click(screen.getByRole('radio', { name: 'Save' }))
  await click('Personal note')
  await userEvent.type(screen.getByRole('textbox'), 'Check the next filing.')
  await click('Save')
  await click('Company notebook')
  expect(await within(screen.getByRole('dialog')).findByText('Check the next filing.')).toBeVisible()
  expect(edits[0].copies[0].source).toBe('section:business')
  expect(agents).toEqual([])
})

it('collapses an answer with a handwritten takeaway and reveals the full text without a run', async () => {
  const { agents } = show('')
  await click('Edit section')
  await userEvent.click(screen.getByRole('radio', { name: 'Structure' }))
  await click('Collapse into takeaway')
  await userEvent.type(screen.getByRole('textbox'), 'Cost trend')
  await click('Collapse without an agent')
  await userEvent.click(await screen.findByText('Cost trend'))
  expect(screen.getByText('Costs fell.')).toBeVisible()
  expect(agents).toEqual([])
})

it('chooses a fold destination on the page and updates the reading copy after review', async () => {
  const { edits, agents } = show('Sales were $2 million and costs fell.')
  await userEvent.click((await screen.findAllByRole('button', { name: 'Edit paragraph' }))[0])
  await click('Fold into…')

  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.getAllByRole('button', { name: /^Fold into / })).toHaveLength(1)
  await click('Fold into Costs fell.')
  expect(await screen.findByText('Sales were $2 million and costs fell.')).toBeVisible()
  expect(agents).toEqual(['research-editor'])
  expect(edits).toHaveLength(0)
  await click('Accept')
  await screen.findByRole('button', { name: 'Personal revision' })
  expect(screen.getByText('Sales were $2 million and costs fell.')).toBeVisible()
  expect(screen.queryByText('Costs fell.')).toBeNull()
})

it('leaves the page unchanged when cancelling destination selection with Escape', async () => {
  const { edits, agents } = show('')
  await userEvent.click((await screen.findAllByRole('button', { name: 'Edit paragraph' }))[0])
  await click('Fold into…')
  await userEvent.keyboard('{Escape}')
  expect(screen.getAllByRole('button', { name: 'Edit paragraph' })).toHaveLength(2)
  expect(agents).toEqual([])
  expect(edits).toEqual([])
})

it('renders a table draft separately from the rest of the selected paragraph', async () => {
  const { edits } = show('| Metric | Amount |\n| --- | --- |\n| Sales | $2 million |')
  const text = (await screen.findByText('Sales were $2 million.')).firstChild!
  const range = document.createRange()
  range.setStart(text, 0)
  range.setEnd(text, text.textContent!.length - 1)
  const reader = text.parentElement!.closest('[data-reading]')!
  await act(() => readers.get(reader)!(range, 'Edit'))
  await userEvent.click(screen.getByRole('radio', { name: 'Structure' }))
  await click('Table')
  await click('Preview revision')
  expect(await screen.findByRole('table')).toHaveTextContent('$2 million')
  expect(edits).toHaveLength(0)
})
