import { ReadingTable } from '../../ui/ReadingTable.tsx'
import { AnalysisText } from '../research/AnalysisText.tsx'
import { SectionProse } from '../research/SectionProse.tsx'
import { tableRows } from './revisions.ts'

export function RenderText({ ticker, text, section }: { ticker: string; text: string; section?: boolean }) {
  const render = (part: string) => section ? <SectionProse ticker={ticker} text={part} /> : <AnalysisText text={part} />
  const rows = tableRows(text)
  return rows ? <ReadingTable rows={rows} cell={render} /> : render(text)
}
