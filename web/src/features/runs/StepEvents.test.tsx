import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { StepEvents } from './StepEvents.tsx'
import { runEvent, runStep } from './testing.ts'

const log = () => screen.getByRole('log', { name: 'Events of Collect NKE', hidden: true })

describe('StepEvents', () => {
  it('groups events under their step', () => {
    const events = [
      runEvent(1, { payload: { text: 'Reading\nthe statements' } }),
      runEvent(2, { step: 'collect:DECK', payload: { text: 'Other company' } }),
    ]

    render(<StepEvents step={runStep()} events={events} />)

    expect(log()).toHaveTextContent('Reading the statements')
    expect(log()).not.toHaveTextContent('Other company')
  })

  it('names a tool call and a refused tool answer', () => {
    const events = [
      runEvent(1, { kind: 'tool_call', payload: { tool: 'propose_mapping', text: '{}' } }),
      runEvent(2, { kind: 'tool_result', payload: { tool: 'propose_mapping', text: 'no such row', failed: true } }),
      runEvent(3, { kind: 'tool_result', payload: { tool: 'read_data', text: 'rows', failed: false } }),
    ]

    render(<StepEvents step={runStep()} events={events} />)

    expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Called propose_mapping',
      'propose_mapping answered: no such row',
    ])
  })

  it('leaves out usage events', () => {
    const events = [
      runEvent(1, { kind: 'step_started', payload: {} }),
      runEvent(2, { kind: 'usage', payload: { estimated_usd: 0.2 } }),
    ]

    render(<StepEvents step={runStep()} events={events} />)

    expect(screen.queryAllByRole('listitem')).toEqual([])
  })

  it('is open while its step works, until the owner closes it', async () => {
    const events = [runEvent(1)]
    const { rerender } = render(<StepEvents step={runStep()} events={events} />)
    expect(log()).toBeVisible()

    await userEvent.click(screen.getByText('Events'))
    rerender(<StepEvents step={runStep()} events={[...events, runEvent(2)]} />)

    expect(log()).not.toBeVisible()
  })

  it('is closed once its step ended, until the owner opens it', async () => {
    render(<StepEvents step={runStep({ status: 'done' })} events={[runEvent(1)]} />)
    expect(log()).not.toBeVisible()

    await userEvent.click(screen.getByText('Events'))

    expect(log()).toBeVisible()
  })

  it('offers nothing for a step that has not started', () => {
    const { container } = render(<StepEvents step={runStep({ status: 'waiting' })} events={[]} />)

    expect(container).toBeEmptyDOMElement()
  })
})
