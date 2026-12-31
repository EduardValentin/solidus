import { Notebook } from '../reading/Notebook.tsx'
import { original } from '../reading/revisions.ts'
import { fireEvent, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { QuestionGroup as Group } from '../../api/thread.ts'
import { renderWithRouter, serve } from '../../testing.tsx'
import { QuestionGroup } from './QuestionGroup.tsx'
import { group, message } from './testing.ts'

function renderGroup(...groups: Group[]) {
  return renderGroupsAs(true, ...groups)
}

function renderGroupsAs(open: boolean, ...groups: Group[]) {
  return renderWithRouter(
    <>
      {groups.map((each) => (
        <QuestionGroup
          key={each.question_id}
          ticker="NKE"
          group={each}
          open={open}
          onOpenChange={() => {}}
          draft=""
          onDraft={() => {}}
          onSent={() => {}}
          busy={false}
        />
      ))}
    </>,
  )
}

const FOLLOW_UP = 'Ask a follow-up to this question'

describe('QuestionGroup', () => {
  it('shows the original question and its follow-ups in order', () => {
    const { container } = renderGroup(
      group(message(1, 'Did cash cover it?'), message(2, 'And before?'), message(3, 'And buybacks?')),
    )

    const summary = container.querySelector('summary')!
    expect(summary).toHaveTextContent('3 Nov 2026')
    expect(summary).toHaveTextContent('Did cash cover it?')
    expect(summary).not.toHaveTextContent('Done')
    expect(screen.getAllByRole('heading', { level: 3 }).map((each) => each.textContent)).toEqual([
      'And before?',
      'And buybacks?',
    ])
    expect(container).toHaveTextContent(/Answer 1.*And before\?.*Answer 2.*And buybacks\?.*Answer 3/)
    expect(container).not.toHaveTextContent(/Follow-up [0-9]|View run|Done/)
  })

  it("shows a failed reply's reason and sends it again", async () => {
    const failed = message(4, 'How many stores?', 'failed', null)
    failed.reply.error = 'Run ended without a reply.'
    const fetched = serve(() => ({ message: failed, question_id: 4, run_id: 9 }))
    renderGroup(group(failed))

    expect(screen.getByText('Run ended without a reply.')).toBeVisible()
    await userEvent.click(screen.getByRole('button', { name: 'Send again' }))

    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/thread/4/retry', { method: 'POST' })
  })

  it('shows a reply at its budget with what was written', () => {
    renderGroup(group(message(5, 'Why did it rise?', 'budget_reached', 'A refund was due.\nIt is $684 million.')))

    expect(screen.getByText('Spending limit reached.')).toBeVisible()
    expect(screen.getByText(/A refund was due/).textContent).toBe('A refund was due.\nIt is $684 million.')
    expect(screen.getByRole('button', { name: 'Send again' })).toBeEnabled()
  })

  it('offers a follow-up only when there is an answer', () => {
    renderGroup(group(message(6, 'Unanswered?', 'cancelled', null)))

    expect(screen.getByText('You stopped the run.')).toBeVisible()
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Send follow-up' })).not.toBeInTheDocument()
  })

  it('closes on Escape and focuses its summary', async () => {
    const { container } = renderGroup(group(message(9, 'Closed by Escape?')))
    const details = container.querySelector('details')!

    screen.getByRole('textbox').focus()
    await userEvent.keyboard('{Escape}')

    expect(details.open).toBe(false)
    expect(container.querySelector('summary')).toHaveFocus()
  })

  it('closes on Escape before it has heard that it opened', () => {
    const { container } = renderGroupsAs(false, group(message(9, 'Just opened?')))
    const details = container.querySelector('details')!

    // The browser opens the element at once and sends its toggle event later.
    details.open = true
    fireEvent.keyDown(details, { key: 'Escape' })

    expect(details.open).toBe(false)
    expect(container.querySelector('summary')).toHaveFocus()
  })

  it('names each follow-up field by its question', async () => {
    const onDraft = vi.fn()
    renderGroup(group(message(7, 'First?')), group(message(8, 'Second?')))
    onDraft.mockClear()

    expect(screen.getByRole('textbox', { name: `${FOLLOW_UP} First?` })).toBeVisible()
    const second = screen.getByRole('textbox', { name: `${FOLLOW_UP} Second?` })
    expect(within(second.closest('form')!).getByRole('button', { name: 'Send follow-up' })).toBeEnabled()
  })
})

it('keeps the docked follow-up available after consolidating the last exchange', async () => {
  const first = message(1, 'Growth?')
  const last = message(2, 'Drivers?')
  const onReply = vi.fn()
  const folded = { ...original('answer:company:1:2', last.text, last.reply.text!), text: '' }
  serve(() => ({ edits: [{ action: 'Consolidate conversation', copies: [folded] }] }))
  renderWithRouter(
    <Notebook ticker="ALFA">
      <QuestionGroup ticker="ALFA" group={group(first, last)} open onOpenChange={() => {}} draft=""
        onDraft={() => {}} busy={false} onSent={() => {}} onReply={onReply} />
    </Notebook>,
  )
  await screen.findByText('Folded answer')
  await userEvent.click(screen.getByRole('button', { name: 'Follow up' }))
  expect(onReply).toHaveBeenCalledOnce()
})
