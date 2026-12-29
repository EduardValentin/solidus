import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Line } from '../line/Line.tsx'
import { panelData, quarters, series, years } from '../testing.ts'

function history(periods: ReturnType<typeof years>, periodType = 'FY') {
  const values = periods.map((_, index) => index + 1)
  return panelData({ periods, period_type: periodType, series: [series(values)] })
}

const draw = (data: ReturnType<typeof history>) => render(<Line data={data} level="trend" stacked={false} />)

describe('chart navigation', () => {
  it('moves through all loaded quarters and stops at both ends', () => {
    draw(history(quarters(24), 'Q'))
    const plot = screen.getByRole('slider')
    for (let step = 0; step < 5; step++) fireEvent.keyDown(plot, { key: 'PageUp' })
    expect(plot).toHaveAccessibleName(/FY2021 Q1 – FY2025 Q4/)
    fireEvent.keyDown(plot, { key: 'PageDown' })
    expect(plot).toHaveAccessibleName(/FY2021 Q2 – FY2026 Q1/)
    fireEvent.dblClick(plot)
    expect(plot).toHaveAccessibleName(/FY2022 Q1 – FY2026 Q4/)
  })

  it('pans horizontally without intercepting page scroll', () => {
    draw(history(years(12)))
    const plot = screen.getByRole('slider')
    plot.parentElement!.getBoundingClientRect = () => ({ width: 500, left: 0 }) as DOMRect
    expect(fireEvent.wheel(plot, { deltaY: 100 })).toBe(true)
    fireEvent.wheel(plot, { deltaX: -200 })
    expect(plot).toHaveAccessibleName('Chart of Revenue, FY2020 – FY2024')
  })

  it('zooms at the cursor and can show the whole history', () => {
    draw(history(years(12)))
    const plot = screen.getByRole('slider')
    plot.parentElement!.getBoundingClientRect = () => ({ width: 500, left: 0 }) as DOMRect
    fireEvent.wheel(plot, { ctrlKey: true, clientX: 0, deltaY: -40 })
    expect(plot).toHaveAccessibleName('Chart of Revenue, FY2022 – FY2024')
    fireEvent.keyDown(plot, { key: 'f' })
    expect(plot).toHaveAccessibleName('Chart of Revenue, FY2015 – FY2026')
  })
})
