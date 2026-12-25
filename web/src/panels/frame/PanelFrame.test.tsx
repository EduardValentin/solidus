import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ComponentProps } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { panel, panelData, series } from '../testing.ts'
import { PanelFrame } from './PanelFrame.tsx'

function draw(changes: Partial<ComponentProps<typeof PanelFrame>> = {}) {
  const props: ComponentProps<typeof PanelFrame> = {
    ticker: 'NKE',
    panel: panel(),
    level: 'glance',
    data: panelData(),
    error: null,
    onRetry: vi.fn(),
    ...changes,
  }
  return { ...render(<PanelFrame {...props} />), props }
}

describe('PanelFrame', () => {
  it('draws the title, the controls slot and the periods under an id other pages link to', () => {
    const { container } = draw({ controls: <button type="button">Extra</button> })

    expect(screen.getByRole('region', { name: 'Revenue' })).toBe(container.querySelector('#panel-7'))
    expect(screen.getByRole('button', { name: 'Extra' })).toBeInTheDocument()
    expect(screen.getByText('FY2024 – FY2026')).toBeInTheDocument()
  })

  it('shows loading', () => {
    draw({ data: undefined })

    expect(screen.getByRole('heading', { name: 'Revenue' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Loading')
  })

  it('shows a failure with a retry button', async () => {
    const { props } = draw({ data: undefined, error: new Error('the service answered 500; try again') })

    expect(screen.getByRole('alert')).toHaveTextContent('Failed to load')
    expect(screen.getByRole('alert')).toHaveTextContent('the service answered 500; try again')
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(props.onRetry).toHaveBeenCalledOnce()
  })

  it('shows the reason a panel is not available', () => {
    draw({
      data: panelData({
        unavailable: 'not available for this company',
        headline: null,
        series: [series([], { missing: 'NKE reports no stores' })],
      }),
    })

    expect(screen.getByText('Not available for this company')).toBeInTheDocument()
    expect(screen.getByText('NKE reports no stores')).toBeInTheDocument()
  })

  it('shows the sentence of a panel that cannot be built, and of a broken one', () => {
    draw({ data: panelData({ unavailable: 'NKE has no stored quarter' }) })
    expect(screen.getByText('NKE has no stored quarter')).toBeInTheDocument()

    draw({ panel: panel({ id: 8, broken: 'the series names no figure' }), data: undefined })
    expect(screen.getByText('the series names no figure')).toBeInTheDocument()
  })

  it('says when there is nothing to show', () => {
    draw({ data: panelData({ periods: [], series: [], headline: null }) })

    expect(screen.getByText('Nothing to show')).toBeInTheDocument()
  })
})
