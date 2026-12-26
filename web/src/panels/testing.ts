import type { Panel, PanelData, PanelSeries, TableData } from '../api/panels.ts'

const sizes = { glance: { w: 3 }, trend: { w: 6 }, all_data: { w: 12 } }

export function panel(changes: Partial<Panel> = {}): Panel {
  return {
    id: 7,
    key: 'revenue',
    type: 'line',
    title: 'Revenue',
    level: 'trend',
    tab: 'overview',
    basis: 'switches',
    sizes,
    series: [],
    stacked: false,
    table: null,
    argument: null,
    origin: 'template',
    hidden: false,
    broken: null,
    ...changes,
  } as Panel
}

export function series(values: (number | null)[], changes: Partial<PanelSeries> = {}): PanelSeries {
  return {
    key: 'revenue',
    label: 'Revenue',
    unit: 'USD',
    axis: null,
    role: null,
    figure: null,
    missing: null,
    points: values.map((value) => ({
      value,
      status: value === null ? 'unmapped' : 'resolved',
      text: value === null ? '—' : String(value),
    })),
    ...changes,
  }
}

/** The same series with "not reported" at the given places. */
export function absent(from: PanelSeries, places: number[]): PanelSeries {
  const notReported = { value: null, status: 'not_reported', text: 'not reported' }
  return { ...from, points: from.points.map((point, index) => (places.includes(index) ? notReported : point)) }
}

export function years(count: number): PanelData['periods'] {
  return Array.from({ length: count }, (_, index) => {
    const year = 2027 - count + index
    return { fiscal_year: year, fiscal_quarter: null, period_end: `${year}-05-31`, label: `FY${year}`, after_transition: null }
  })
}

/** The latest quarters up to the last one of fiscal 2026. */
export function quarters(count: number): PanelData['periods'] {
  return Array.from({ length: count }, (_, index) => {
    const back = count - 1 - index
    const year = 2026 - Math.floor(back / 4)
    const quarter = 4 - (back % 4)
    return { fiscal_year: year, fiscal_quarter: quarter, period_end: null, label: `FY${year} Q${quarter}`, after_transition: null }
  })
}

export function panelData(changes: Partial<PanelData> = {}): PanelData {
  return {
    panel_id: 7,
    company: 'NKE',
    type: 'line',
    title: 'Revenue',
    period_type: 'FY',
    follows_period_switch: true,
    periods: years(3),
    more_periods: 0,
    series: [series([1, 2, 3])],
    headline: {
      label: 'Revenue',
      unit: 'USD',
      period: 'FY2026',
      value: 46_398_000_000,
      last_known: null,
      previous_period: 'FY2025',
      previous: 46_309_000_000,
      change_pct: 0.19,
      history: [44_000_000_000, 46_000_000_000, 46_398_000_000],
    },
    members: null,
    table: null,
    gap: null,
    unavailable: null,
    ...changes,
  }
}

/** A table of the service: the first cell of a row is its name; a number reads as written. */
export function table(columns: string[], rows: (string | number)[][], changes: Partial<TableData> = {}): TableData {
  return {
    name: 'income_statement',
    title: 'Income statement (millions of US dollars)',
    columns,
    rows: rows.map((cells) => ({
      figure: null,
      cells: cells.map((cell) => ({
        text: String(cell),
        value: typeof cell === 'number' ? cell : null,
        unit: typeof cell === 'number' ? 'USD' : null,
      })),
    })),
    preview_rows: [],
    notes: [],
    ...changes,
  }
}
