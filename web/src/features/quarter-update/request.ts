import type { QuarterUpdate } from '../../api/quarterUpdate.ts'

/** Stands for the waiting KPIs among the unchecked section keys and judgment targets. */
export const KPIS = 'kpis'

export const updateTitle = ({ quarter, period_end }: QuarterUpdate) => `Update for ${quarter ?? period_end}`

/** The request of a run for what is left checked. An empty list stays, as the service fills a field left out. */
export function updateRequest({ sections, judgments }: QuarterUpdate, unchecked: ReadonlySet<string>) {
  const checked = (name: string) => !unchecked.has(name)
  return {
    sections: sections.map(({ key }) => key).filter(checked),
    judgments: judgments.map(({ target }) => target).filter(checked),
    kpis: checked(KPIS),
  }
}
