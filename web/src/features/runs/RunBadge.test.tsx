import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { RunBadge, StepBadge } from './RunBadge.tsx'
import { run, runStep } from './testing.ts'

describe('RunBadge', () => {
  it.each([
    ['queued', 'waiting', '◷Waiting'],
    ['running', 'working', '▶Working'],
    ['completed', 'done', '✓Done'],
    ['failed', 'failed', '×Failed'],
    ['cancelled', 'cancelled', '■Cancelled'],
    ['budget_reached', 'budget reached', '⊣Budget reached'],
  ] as const)("shows a %s run with a symbol and the service's word", (status, status_label, shown) => {
    const { container } = render(<RunBadge run={run({ status, status_label })} />)

    expect(container).toHaveTextContent(shown)
  })

  it.each([
    ['waiting', null, '◷Waiting'],
    ['running', null, '▶Running'],
    ['done', 'completed', '✓Done'],
    ['failed', 'failed', '×Failed'],
    ['failed', 'budget_reached', '⊣Budget reached'],
    ['failed', 'cancelled', '■Cancelled'],
  ] as const)('shows a %s step that ended %s as %s', (status, outcome, shown) => {
    const { container } = render(<StepBadge step={runStep({ status, outcome })} />)

    expect(container).toHaveTextContent(shown)
  })
})
