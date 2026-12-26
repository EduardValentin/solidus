import type { Layout, Panel } from '../../../api/panels.ts'
import type { Template } from '../../../api/templates.ts'

/** Whether the company's page shows its template's panels in another way than the template does. */
export function changedByCompany(layout: Layout, template: Template): boolean {
  const own = layout.panels.filter((panel) => panel.origin === 'company')
  const asArranged = [...template.panels, ...own]
  return layout.hidden.length > 0 || String(layout.panels.map(look)) !== String(asArranged.map(look))
}

const look = ({ id, level, tab, title }: Panel) => JSON.stringify([id, level, tab, title])
