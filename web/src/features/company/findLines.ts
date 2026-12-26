import type { PanelLine } from '../../api/panels.ts'

/** The lines that match what was typed, by name or abbreviation; the panels while nothing is typed. */
export function findLines(lines: PanelLine[], query: string): PanelLine[] {
  const wanted = query.trim().toLowerCase()
  if (!wanted) return lines.filter((line) => line.kind === 'panel')
  const namesOf = (line: PanelLine) => [line.label, ...line.abbreviations]
  // A panel is also found by what names the series that bears its title, which is not listed again.
  const names = (line: PanelLine) =>
    line.kind !== 'panel'
      ? namesOf(line)
      : lines.filter((each) => each.panel_id === line.panel_id && repeatsItsPanel(each)).flatMap(namesOf).concat(namesOf(line))

  return lines.filter((line) => !repeatsItsPanel(line) && names(line).some((name) => name.toLowerCase().includes(wanted)))
}

const repeatsItsPanel = ({ kind, label, panel }: PanelLine) => kind === 'series' && label === panel
