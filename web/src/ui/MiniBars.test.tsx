import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { MiniBars } from './MiniBars.tsx'

describe('MiniBars', () => {
  it('is hidden from screen readers and marks the latest bar', () => {
    const { container } = render(<MiniBars values={[10, 20, 40]} />)
    const bars = container.querySelectorAll('rect')

    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
    expect([...bars].map((bar) => bar.getAttribute('height'))).toEqual(['8.5', '17', '34'])
    expect(bars[0]).toHaveClass('fill-series-one')
    expect(bars[2]).toHaveClass('fill-latest-one')
  })

  it('leaves a gap for a year without an amount', () => {
    const { container } = render(<MiniBars values={[10, null, 40]} />)

    expect([...container.querySelectorAll('rect')].map((bar) => bar.getAttribute('x'))).toEqual([
      '5.44',
      '73.44',
    ])
  })
})
