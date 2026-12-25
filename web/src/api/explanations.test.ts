import { waitFor } from '@testing-library/react'
import { createElement } from 'react'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../testing.tsx'
import { useExplainFigure, useExplanations } from './explanations.ts'

const REVENUE = { source: 'breakdown', name: 'segments/North America & Europe' }

function mount(enabled: boolean) {
  function Probe() {
    useExplainFigure('NKE', REVENUE, 'Q', enabled)
    useExplanations('panel_type', enabled)
    return null
  }
  return renderWithClient(createElement(Probe))
}

describe('explanations', () => {
  it('asks nothing until enabled', () => {
    const fetched = serve(() => ({}))

    mount(false)

    expect(fetched).not.toHaveBeenCalled()
  })

  it('asks with the figure and the period type', async () => {
    const fetched = serve(() => ({}))

    const { client } = mount(true)

    await waitFor(() => expect(fetched).toHaveBeenCalledTimes(2))
    expect(fetched.mock.calls.map(([url]) => url)).toEqual([
      '/api/companies/NKE/figures/explain?source=breakdown&name=segments%2FNorth+America+%26+Europe&period_type=Q',
      '/api/explanations?kind=panel_type&limit=200',
    ])
    expect(
      client.getQueryCache().find({ queryKey: ['explain', 'NKE', 'breakdown', REVENUE.name, 'Q'] }),
    ).toBeDefined()
    expect(client.getQueryCache().find({ queryKey: ['explanations', 'panel_type'] })).toBeDefined()
  })
})
