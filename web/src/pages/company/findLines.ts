import type { PanelLine } from '../../api/panels.ts'

/** The lines that match what was typed, by name or abbreviation; the panels while nothing is typed. */
export function findLines(lines: PanelLine[], query: string): PanelLine[] {
  const wanted = query.trim().toLowerCase()
  if (!wanted) return lines.filter((line) => line.kind === 'panel')
  return lines.filter(
    (line) =>
      !repeatsItsPanel(line) && [line.label, ...line.abbreviations].some((name) => name.toLowerCase().includes(wanted)),
  )
}

const repeatsItsPanel = ({ kind, label, panel }: PanelLine) => kind === 'series' && label === panel
