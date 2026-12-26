import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { StepList } from './StepList.tsx'
import { runEvent, runStep } from './testing.ts'

const step = (key: string, changes: Partial<Run['steps'][number]> = {}) =>
  runStep({ key, label: key, status: 'done', ...changes })

const items = () => within(screen.getByRole('list', { name: 'Steps' })).getAllByRole('listitem')
const log = (name: string) => screen.queryByRole('log', { name: `Events of ${name}` })

const LONG = Array.from({ length: 12 }, (_, place) => step(`step ${place}`))
const FAILED = step('write.verdict', { status: 'failed', outcome: 'failed', error: 'overloaded' })

describe('StepList', () => {
  it("shows the steps in the service's order, each with its state", () => {
    render(
      <StepList
        steps={[step('Collect NKE'), step('Collect DECK', { status: 'running' }), step('Sum', { status: 'waiting' })]}
        events={[]}
      />,
    )

    expect(items().map((item) => item.textContent)).toEqual([
      expect.stringMatching(/^DoneCollect NKE/),
      expect.stringMatching(/^RunningCollect DECK/),
      expect.stringMatching(/^WaitingSum/),
    ])
  })

  it("opens a failed step on its reason and keeps a finished one's detail closed", () => {
    render(<StepList steps={[step('refresh', { findings: ['Revenue has no source.'] }), FAILED]} events={[]} />)

    expect(screen.getByText('overloaded')).toBeVisible()
    expect(screen.getByText('Revenue has no source.')).not.toBeVisible()
  })

  it("names a step's findings", () => {
    render(<StepList steps={[step('Judge', { status: 'failed', findings: ['Capex has two.'] })]} events={[]} />)

    expect(screen.getByRole('list', { name: 'Findings of Judge' })).toHaveTextContent('Capex has two.')
  })

  it('keeps what the owner opened or closed while the run goes on', async () => {
    const working = step('collect:NKE', { label: 'Collect NKE', status: 'running' })
    const { rerender } = render(<StepList steps={[working]} events={[runEvent(1)]} />)
    expect(log('Collect NKE')).toHaveTextContent('event 1')

    await userEvent.click(screen.getByText('Collect NKE'))
    rerender(<StepList steps={[working]} events={[runEvent(1), runEvent(2)]} />)

    await vi.waitFor(() => expect(log('Collect NKE')).toBeNull())
  })

  it('shows the latest events of a long step and pages the earlier ones in', async () => {
    const events = Array.from({ length: 150 }, (_, place) => runEvent(place + 1))
    render(<StepList steps={[step('collect:NKE', { status: 'running' })]} events={events} />)

    const shown = () => within(screen.getByRole('log')).getAllByRole('listitem')
    expect(shown()).toHaveLength(100)

    await userEvent.click(screen.getByRole('button', { name: 'Show earlier (50 events)' }))

    expect(shown()).toHaveLength(150)
  })

  it('offers no filter for a short run', () => {
    render(<StepList steps={[step('refresh'), FAILED]} events={[]} />)

    expect(screen.queryByRole('combobox')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Failed step' })).toBeNull()
  })

  it('shows the steps of one state of a long run, and jumps to the failed one', async () => {
    Element.prototype.scrollIntoView = vi.fn()
    render(<StepList steps={[...LONG, FAILED]} events={[]} />)

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Show' }), 'Done')
    expect(items()).toHaveLength(12)
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Show' }), 'Waiting')
    expect(screen.getByText('No such step.')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Failed step' }))

    expect(items().at(-1)!.querySelector('summary')).toHaveFocus()
  })
})
