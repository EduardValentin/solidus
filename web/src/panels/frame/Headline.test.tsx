import { render } from '@testing-library/react'
import type { ComponentProps } from 'react'
import { describe, expect, it } from 'vitest'

import { panelData } from '../testing.ts'
import { Headline } from './Headline.tsx'

const stale = {
  ...panelData().headline!,
  label: 'Return on invested capital',
  unit: 'percent',
  period: 'FY2025',
  value: null,
  last_known: { period: 'FY2020', value: 14.12 },
  previous_period: null,
  previous: null,
  change_pct: null,
}
const words = (title: string, headline: ComponentProps<typeof Headline>['headline'] = stale) => render(<Headline title={title} headline={headline} />).container.textContent

describe('Headline', () => {
  it('says the latest period has no figure, and the last one known with its year', () => {
    expect(words('Return on invested capital')).toBe('No FY2025 figure. Last known: 14.1% in FY2020.')
  })

  it('names the figure where the panel is called something else', () => {
    expect(words('Returns')).toBe('Return on invested capital: no FY2025 figure. Last known: 14.1% in FY2020.')
  })

  it('takes a change’s direction from its numbers, not from its sentence', () => {
    const fell = { ...stale, label: 'Up-front costs', value: 14.1, previous: 16, previous_period: 'FY2024' }
    const { container } = render(<Headline title="Up-front costs" headline={fell} />)

    expect(container.querySelector('[data-direction]')).toHaveAttribute('data-direction', 'loss')
  })

  it('stops at the period when no value was ever known', () => {
    expect(words('Return on invested capital', { ...stale, last_known: null })).toBe('No FY2025 figure.')
  })
})
