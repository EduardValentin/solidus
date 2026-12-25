import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { RunOutcome } from './RunOutcome.tsx'
import { run } from './testing.ts'

const outcome = (changes: Partial<Run>) => render(<RunOutcome run={run(changes)} />).container

describe('RunOutcome', () => {
  it('shows the result of a finished run', () => {
    const shown = outcome({ status: 'completed', result: 'Closed 2 gaps.\nOne is left.' })

    expect(shown).toHaveTextContent('Closed 2 gaps. One is left.')
  })

  it('shows the reason of a failed run', () => {
    const shown = outcome({ status: 'failed', error: 'the model was overloaded' })

    expect(shown).toHaveTextContent('The run failed: the model was overloaded')
  })

  it('says interrupted by a restart', () => {
    const shown = outcome({ status: 'failed', error: 'interrupted by a restart' })

    expect(shown).toHaveTextContent('interrupted by a restart')
  })

  it('says budget reached and not failed', () => {
    const shown = outcome({ status: 'budget_reached', result: 'Closed 1 gap.' })

    expect(shown).toHaveTextContent('Budget reached: the run stopped at its budget of $3.00.')
    expect(shown).toHaveTextContent('Closed 1 gap.')
    expect(shown).not.toHaveTextContent(/fail/i)
  })

  it('says cancelled', () => {
    expect(outcome({ status: 'cancelled' })).toHaveTextContent('Cancelled: the run was stopped.')
  })

  it('shows nothing while the run works', () => {
    expect(outcome({ status: 'running' })).toBeEmptyDOMElement()
  })
})
