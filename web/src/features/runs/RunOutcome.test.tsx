import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { RunOutcome } from './RunOutcome.tsx'
import { run } from './testing.ts'

const outcome = (changes: Partial<Run>) => render(<RunOutcome run={run(changes)} />).container
const estimate = (name: string) => screen.getByRole('progressbar', { name })

describe('RunOutcome', () => {
  it('shows the result of a finished run', () => {
    const shown = outcome({ status: 'completed', result: 'Closed 2 gaps.\nOne is left.' })

    expect(shown).toHaveTextContent('Closed 2 gaps. One is left.')
  })

  it('shows the reason of a failed run', () => {
    outcome({ status: 'failed', error: 'the model was overloaded' })

    expect(screen.getByRole('alert')).toHaveTextContent('the model was overloaded')
  })

  it('says interrupted by a restart', () => {
    const shown = outcome({ status: 'failed', error: 'interrupted by a restart' })

    expect(shown).toHaveTextContent('interrupted by a restart')
  })

  it('says budget reached and not failed', () => {
    const shown = outcome({ status: 'budget_reached', status_label: 'budget reached', result: 'Closed 1 gap.' })

    expect(screen.getAllByText('Budget reached')).toHaveLength(1)
    expect(shown).toHaveTextContent('Closed 1 gap.')
    expect(shown).not.toHaveTextContent(/fail/i)
  })

  it('says a cancelled run is cancelled once', () => {
    outcome({ status: 'cancelled', status_label: 'cancelled' })

    expect(screen.getAllByText('Cancelled')).toHaveLength(1)
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows no ending while the run works', () => {
    expect(outcome({ status: 'running', result: 'Closed 1 gap.' })).not.toHaveTextContent(/Closed|stopped|failed/)
  })

  it('folds the lines of a long result after the second', () => {
    outcome({ status: 'completed', result: 'Peers: DECK.\n11 of 18 passed.\nThe rest of it.' })

    expect(screen.getByText('The rest of it.')).not.toBeVisible()
  })

  it('offers no full result when the rest of it is already shown as findings', () => {
    outcome({
      status: 'completed',
      result: 'Peers: DECK.\n11 of 18 passed.\nCapex has two.',
      steps: [{ ...run().steps[0], findings: ['Capex has two.'] }],
    })

    expect(screen.queryByText('Full result')).not.toBeInTheDocument()
  })

  it("shows what the run used of its budget and the service's note on the estimate", () => {
    outcome({ estimated_usd: 0.42 })

    expect(estimate('$0.42 of $3.00')).toHaveAttribute('value', '0.42')
    expect(screen.getByText(run().estimate_note)).toBeVisible()
  })

  it('fills the bar at the budget and still says what was spent', () => {
    outcome({ status: 'budget_reached', estimated_usd: 3.01 })

    expect(estimate('$3.01 of $3.00')).toHaveAttribute('value', '3')
  })

  it('reads an estimate below a cent as under a cent', () => {
    outcome({ estimated_usd: 0.004 })

    expect(estimate('under $0.01 of $3.00')).toBeInTheDocument()
  })

  it('reads the estimate of a failed run as the least it used', () => {
    outcome({ status: 'failed', estimated_usd: 0.42 })

    expect(estimate('At least $0.42 of $3.00')).toBeInTheDocument()
  })
})
