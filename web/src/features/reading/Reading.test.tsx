import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'

import type { Edit } from '../../api/notebook.ts'
import { renderWithRouter, serve } from '../../testing.tsx'
import { Notebook, NotebookButton } from './Notebook.tsx'
import { Reading } from './Reading.tsx'
import { original } from './revisions.ts'

function show(result: string) {
  const edits: Edit[] = []
  const agents: string[] = []
  serve((method, url, body) => {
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
  await click('Collapse into takeaway')
  await userEvent.type(screen.getByRole('textbox'), 'Cost trend')
  await click('Collapse without an agent')
  await userEvent.click(await screen.findByText('Cost trend'))
  expect(screen.getByText('Costs fell.')).toBeVisible()
  expect(agents).toEqual([])
})
