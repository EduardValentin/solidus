import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { panel, panelData, series, years } from '../../panels/testing.ts'
import { renderWithRouter, serve } from '../../testing.tsx'
import { SectionProse } from './SectionProse.tsx'

function show(text: string, panels = [panel({ id: 4, type: 'figure', level: 'glance', title: 'Free cash flow' })]) {
  serve((_method, url) =>
    url.includes('/layout')
      ? { panels }
      : panelData({
          periods: years(8),
          series: [series([1, 2, 3, 4, 5, 6, 7, 8])],
          headline: {
            label: 'Free cash flow',
            value: 8,
            unit: 'USD',
            period: 'FY2026',
            history: [6, 7, 8],
            last_known: null,
            previous_period: null,
            previous: null,
            change_pct: null,
          },
        }),
  )
  return renderWithRouter(<SectionProse ticker="NKE" text={text} />)
}

describe('SectionProse', () => {
  it('draws a referred panel at glance with a link to it', async () => {
    show('Before.\n\n[[panel:4]]\n\nAfter.')

    const reference = await screen.findByRole('region', { name: 'Free cash flow' })
    expect(await within(reference).findByText('FY2022 – FY2026')).toBeVisible()
    expect(within(reference).queryByRole('slider')).not.toBeInTheDocument()
    expect(within(reference).getByRole('link', { name: 'View panel' })).toHaveAttribute('href', '/companies/NKE#panel-4')
    expect(screen.getByText('Before.')).toBeVisible()
    expect(screen.getByText('After.')).toBeVisible()
    expect(screen.queryByText(/\[\[panel/)).not.toBeInTheDocument()
  })

  it('leaves sources without a filing reference as text', () => {
    show('News. [Reuters, company update, 2026]')
    expect(screen.getByText(/Reuters/)).toBeVisible()
    expect(screen.queryByRole('button')).toBeNull()
  })

  it('says when a referred panel is gone', async () => {
    show('[[panel:99]]')

    expect(await screen.findByText('This panel is no longer on the page')).toBeVisible()
  })

  it('renders no table and no heading', () => {
    const { container } = show('# A heading\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n<b>raw</b> [a link](https://example.com)')

    expect(screen.queryByRole('heading')).not.toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
    expect(container.querySelector('b')).toBeNull()
  })

  it('draws the allowed elements and mutes a source in brackets', () => {
    const { container } = show('**Who** pays _NIKE_? [annual report 2026, business]\n\n- One\n\n> Quoted')

    expect(container.querySelector('strong')).toHaveTextContent('Who')
    expect(container.querySelector('em')).toHaveTextContent('NIKE')
    expect(container.querySelector('li')).toHaveTextContent('One')
    expect(container.querySelector('blockquote')).toHaveTextContent('Quoted')
    const citation = screen.getByRole('button', { name: 'annual report 2026, business' })
    expect(citation.closest('p')).toHaveTextContent('Who pays NIKE? [annual report 2026, business]')
  })
})
