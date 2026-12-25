import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { run } from './testing.ts'
import { UsageSummary } from './UsageSummary.tsx'

const usage = [
  { model: 'claude-haiku-5-5', input_tokens: 12000, output_tokens: 300, cache_read_tokens: 5000, cache_write_tokens: 200 },
  { model: 'claude-sonnet-5-6', input_tokens: 40, output_tokens: 5, cache_read_tokens: 0, cache_write_tokens: 0 },
]

describe('UsageSummary', () => {
  it("shows tokens per model and the estimate with the service's note", () => {
    render(<UsageSummary run={run({ estimated_usd: 0.42, usage })} />)

    expect(screen.getByRole('progressbar', { name: '$0.42 of $3.00 estimated' })).toHaveAttribute('value', '0.42')
    expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'claude-haiku-5-5: 12,000 input, 300 output, 5,000 cache read, 200 cache write tokens',
      'claude-sonnet-5-6: 40 input, 5 output, 0 cache read, 0 cache write tokens',
    ])
    expect(screen.getByText(run().estimate_note)).toBeVisible()
  })

  it('reads an estimate below a cent as under a cent', () => {
    render(<UsageSummary run={run({ estimated_usd: 0.004 })} />)

    expect(screen.getByRole('progressbar', { name: 'under $0.01 of $3.00 estimated' })).toBeInTheDocument()
  })

  it('reads the estimate of a failed run as the least it used', () => {
    render(<UsageSummary run={run({ status: 'failed', estimated_usd: 0.42 })} />)

    expect(screen.getByRole('progressbar', { name: 'At least $0.42 of $3.00 estimated' })).toBeInTheDocument()
  })
})
