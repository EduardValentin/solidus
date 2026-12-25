import { render, screen } from '@testing-library/react'
import { createElement } from 'react'
import { describe, expect, it } from 'vitest'

import { PanelFrame } from './frame/PanelFrame.tsx'
import { componentFor } from './registry.ts'
import { panel, panelData } from './testing.ts'

const TYPES = ['line', 'bar', 'bar_line', 'table', 'figure', 'assumption_actual', 'built_table']

describe('registry', () => {
  // Fails until every type has its component; make it a plain `it` with the last one.
  it.fails('finds a component for each of the seven types', () => {
    expect(TYPES.filter((type) => componentFor(type) === undefined)).toEqual([])
  })

  it('draws the unknown-type notice for any other', () => {
    expect(componentFor('pie')).toBeUndefined()
    expect(componentFor('toString')).toBeUndefined()

    render(
      createElement(PanelFrame, {
        ticker: 'NKE',
        panel: panel({ type: 'pie' }),
        level: 'trend',
        data: panelData({ type: 'pie' }),
        error: null,
        onRetry: () => {},
        onLevel: () => {},
      }),
    )

    expect(screen.getByText(/this app cannot draw a “pie” panel/i)).toBeInTheDocument()
  })
})
