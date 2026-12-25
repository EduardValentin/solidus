import type { Panel, PanelData, PanelSeries } from '../../api/panels.ts'

type SeriesDescription = Extract<Panel, { broken: null }>['series'][number]

/** The period type of the values a panel shows; `period_type` only echoes the page's when the panel ignores it. */
export function shownPeriodType({ follows_period_switch, period_type, periods }: PanelData): string {
  if (follows_period_switch) return period_type
  return periods.some((period) => period.fiscal_quarter !== null) ? 'Q' : 'FY'
}

/** The description a drawn series comes from; one of every member, such as `segments/*`, has a series for each. */
export function descriptionOf(panel: Panel, { key }: PanelSeries): SeriesDescription | undefined {
  if (panel.broken !== null) return undefined
  return (
    panel.series.find((each) => each.key === key) ??
    panel.series.find((each) => each.figure?.name.endsWith('/*') && key.startsWith(`${each.key}/`))
  )
}
