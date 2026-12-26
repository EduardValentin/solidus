import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StepList } from './StepList.tsx'
import { runStep } from './testing.ts'

const items = () => screen.getAllByRole('listitem')

describe('StepList', () => {
  it('shows each step with its label and state', () => {
    const steps = [
      runStep({ key: 'a', label: 'Collect NKE', status: 'done' }),
      runStep({ key: 'b', label: 'Collect DECK', status: 'running' }),
      runStep({ key: 'c', label: 'Summary', status: 'waiting' }),
    ]

    render(<StepList steps={steps} events={[]} />)

    expect(items().map((item) => item.textContent)).toEqual([
      expect.stringContaining('Collect DECK▶Running'),
      expect.stringContaining('Summary◷Waiting'),
      expect.stringContaining('Collect NKE✓Done'),
    ])
  })

  it("shows a failed step's reason", () => {
    render(<StepList steps={[runStep({ status: 'failed', outcome: 'failed', error: 'the SEC did not answer' })]} events={[]} />)

    expect(items()[0]).toHaveTextContent('×Failed')
    expect(items()[0]).toHaveTextContent('the SEC did not answer')
  })

  it("shows a step's findings", () => {
    render(<StepList steps={[runStep({ findings: ['Revenue has no source.', 'Capex has two.'] })]} events={[]} />)

    const findings = screen.getByRole('list', { name: 'Findings of Collect NKE' })
    expect(findings).toHaveTextContent('Revenue has no source.')
    expect(findings).toHaveTextContent('Capex has two.')
  })
})
