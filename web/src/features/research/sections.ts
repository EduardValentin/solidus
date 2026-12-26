import { isCall, type ResearchItem, type SectionItem } from '../../api/research.ts'

export const sectionKey = ({ item }: SectionItem) => item.replace(/^section:/, '')

export const newestCallsFirst = (calls: SectionItem[]) =>
  calls.toSorted((first, second) => second.item.localeCompare(first.item))

/** The sections in the order they are read: the reports as the service lists them, then the calls, newest first. */
export function readingOrder(items: ResearchItem[]) {
  const sections = items.filter((item): item is SectionItem => item.kind === 'section')
  return [...sections.filter((section) => !isCall(section)), ...newestCallsFirst(sections.filter(isCall))]
}

/** The section the address names, else the verdict or the first report that can be read. */
export function openSection(sections: SectionItem[], hash: string, anchorOf: (key: string) => string) {
  const name = hash.slice(1)
  return (
    sections.find((section) => anchorOf(sectionKey(section)) === name) ??
    sections.find((section) => section.state === 'passed') ??
    sections[0]
  )
}
