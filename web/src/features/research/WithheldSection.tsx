import type { SectionItem } from '../../api/research.ts'
import { withheldWords } from './withheldWords.ts'

/** What stands in place of a text that did not pass its check: the findings and none of the text. */
export function WithheldSection({ section }: { section: SectionItem }) {
  return (
    <>
      <p className="mt-14 mb-8 font-heading">{withheldWords(section.findings_count)}</p>
      <ul className="my-8 max-w-[65ch] pl-20">
        {section.findings?.map((finding, place) => <li key={place}>{finding.text}</li>)}
      </ul>
    </>
  )
}
