import type { SectionItem } from '../../api/research.ts'
import { Prose } from '../../ui/Prose.tsx'
import { withheldWords } from './withheldWords.ts'

/** What stands in place of a text that did not pass its check: the findings and none of the text. */
export function WithheldSection({ section }: { section: SectionItem }) {
  return (
    <Prose>
      <p className="font-medium">{withheldWords(section.findings_count)}</p>
      <ul>{section.findings?.map((finding, place) => <li key={place}>{finding.text}</li>)}</ul>
    </Prose>
  )
}
