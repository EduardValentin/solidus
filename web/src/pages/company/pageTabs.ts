import type { Layout, Panel, Tab } from '../../api/panels.ts'

export type PageTab = { key: Tab; label: string; panels: Panel[] }

const WITH_FIXED_CONTENT: Tab[] = ['overview', 'peers']

/** The tabs of a company's page in order, each with its panels; one with nothing on it is left out. */
export function tabsOf({ tabs, panels }: Pick<Layout, 'tabs' | 'panels'>): PageTab[] {
  return tabs
    .map((tab) => ({ ...tab, panels: panels.filter((panel) => panel.tab === tab.key) }))
    .filter((tab) => tab.panels.length > 0 || WITH_FIXED_CONTENT.includes(tab.key))
}

/** The tab an address names, as `#cash-debt` or by a panel on it, as `#panel-7`; else the first one with panels. */
export function tabNamed(tabs: PageTab[], hash: string): PageTab | undefined {
  const name = hash.slice(1)
  return (
    tabs.find((tab) => tab.key === name || tab.panels.some((panel) => `panel-${panel.id}` === name)) ??
    tabs.find((tab) => tab.panels.length > 0) ??
    tabs[0]
  )
}

/** On a phone the latest quarter comes before the first chart, unless the owner has ordered the panels. */
export function phoneOrder(panels: Panel[], defaults: Layout['defaults'], isChart: (type: string) => boolean): Panel[] {
  const usual = defaults.map(({ id }) => id).filter((id) => panels.some((panel) => panel.id === id))
  const quarter = panels.find((panel) => panel.table === 'quarter_results')
  const chart = panels.findIndex((panel) => isChart(panel.type))
  if (!quarter || chart < 0 || panels.indexOf(quarter) < chart) return panels
  if (panels.some((panel, place) => panel.id !== usual[place])) return panels
  return [...panels.slice(0, chart), quarter, ...panels.slice(chart).filter((panel) => panel !== quarter)]
}
