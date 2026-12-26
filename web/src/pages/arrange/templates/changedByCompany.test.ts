import { describe, expect, it } from 'vitest'

import type { Layout } from '../../../api/panels.ts'
import { standard, untouchedLayout } from '../testing.ts'
import { changedByCompany } from './changedByCompany.ts'

const changed = (change: (layout: Layout) => void) => {
  const layout = untouchedLayout()
  change(layout)
  return changedByCompany(layout, standard())
}

describe('changedByCompany', () => {
  it('finds nothing on a page that shows its template as it is, whatever its own panels', () => {
    expect(changed(() => {})).toBe(false)
    expect(changed(({ panels }) => (panels[4].title = 'Shops'))).toBe(false)
    expect(changed(({ panels }) => (panels[4].level = 'all_data'))).toBe(false)
  })

  it.each<[string, (layout: Layout) => void]>([
    ['order', ({ panels }) => panels.splice(0, 2, panels[1], panels[0])],
    ['order, by an own panel among them', ({ panels }) => panels.unshift(panels.pop()!)],
    ['level', ({ panels }) => (panels[1].level = 'glance')],
    ['tab', ({ panels }) => (panels[1].tab = 'statements')],
    ['title', ({ panels }) => (panels[1].title = 'Cash')],
    [
      'hidden panels',
      ({ panels, hidden }) => {
        const [last] = panels.splice(3, 1)
        hidden.push({ id: last.id, key: last.key, title: last.title, level: last.level, tab: last.tab })
      },
    ],
  ])('finds a change of the %s', (_what, change) => {
    expect(changed(change)).toBe(true)
  })
})
