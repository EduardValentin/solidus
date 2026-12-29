import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { PricePlot } from './PricePlot.tsx'

it('marks the first available moving average when price is hidden', () => {
  const days = Array.from({ length: 20 }, (_, i) => new Date(Date.UTC(2026, 0, i + 1)).toISOString().slice(0, 10))
  const history = {
    days,
    close: days.map(() => 50),
    averages: { 20: days.map((_, i) => i === 19 ? 50 : null) },
  }
  const view = { start: 0, size: 20, count: 20, min: 2, change() {}, reset() {} }

  render(<PricePlot history={history} view={view} averages={['20']} hidden={['price']} expanded={false} />)

  const plot = screen.getByRole('slider', { name: 'Indicators' })
  expect(plot.querySelector('[data-average="20"]')).toHaveStyle({ left: '100%', top: '50%' })
  expect(plot).toHaveAttribute('aria-valuetext', expect.stringContaining('20D $50.00'))
})
