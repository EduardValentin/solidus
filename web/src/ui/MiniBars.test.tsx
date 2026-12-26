import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { MiniBars } from './MiniBars.tsx'

describe('MiniBars', () => {
  it('is hidden from screen readers and marks the latest bar', () => {
    const { container } = render(<MiniBars values={[10, 20, 40]} />)
    const bars = container.querySelectorAll('rect')

    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
    expect([...bars].map((bar) => bar.getAttribute('height'))).toEqual(['8.5', '17', '34'])
    expect(bars[0]).not.toHaveAttribute('data-latest')
    expect(bars[2]).toHaveAttribute('data-latest')
  })

  it('leaves a gap for a year without an amount', () => {
    const { container } = render(<MiniBars values={[10, null, 40]} />)

    expect([...container.querySelectorAll('rect')].map((bar) => bar.getAttribute('x'))).toEqual([
      '5.44',
      '73.44',
    ])
  })

  it('draws negative values below a zero baseline', () => {
    const { container } = render(<MiniBars values={[30, -10, 0]} />)
    const bars = container.querySelectorAll('rect')
    const attributes = (name: string) => [...bars].map((bar) => bar.getAttribute(name))

    expect(attributes('y')).toEqual(['1', '26.5', '26.5'])
    expect(attributes('height')).toEqual(['25.5', '8.5', '0'])
    expect(container.querySelector('line')).toHaveAttribute('y1', '26.5')
  })

  it('draws no baseline while every value is positive', () => {
    const { container } = render(<MiniBars values={[1, 2]} />)

    expect(container.querySelector('line')).toBeNull()
  })
})
