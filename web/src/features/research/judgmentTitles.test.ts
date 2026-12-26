import { describe, expect, it } from 'vitest'

import type { components } from '../../api/schema'
import { panel } from '../../panels/testing.ts'
import { withJudgmentTitles } from './judgmentTitles.ts'
import { judgment, section } from './testing.ts'

const eps = { key: 'eps', label: 'Diluted EPS', figure: { source: 'metric', name: 'eps' } } as components['schemas']['SeriesDescription']
const PANELS = [panel({ id: 5, title: 'Revenue and margins', series: [eps] })]

const titled = (target: string, title: string) =>
  withJudgmentTitles([judgment(target, { title, shown_with: null })], PANELS)[0]!.title

describe('withJudgmentTitles', () => {
  it.each([
    ['panel:5', '5', 'Revenue and margins'],
    ['panel:9', '9', 'Panel 9'],
    ['line:metric:eps', 'metric:eps', 'Diluted EPS'],
    ['line:line_item:net_income', 'line_item:net_income', 'Net income'],
    ['line:metric:gross_margin_pct', 'metric:gross_margin_pct', 'Gross margin'],
    ['line:breakdown:segments/North America', 'breakdown:segments/North America', 'North America'],
    ['kpi:stores_opened', 'stores_opened', 'Stores opened'],
  ])('names the judgment of %s, which the service titles %s, "%s"', (target, title, name) => {
    expect(titled(target, title)).toBe(name)
  })

  it('leaves the standard judgments and the sections as the service titles them', () => {
    const items = [section(), judgment()]

    expect(withJudgmentTitles(items, PANELS)).toEqual(items)
  })
})
