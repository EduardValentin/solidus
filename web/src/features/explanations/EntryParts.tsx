import type { FigureExplanation } from '../../api/explanations.ts'
import { PART_HEADING } from './styles.ts'

export function EntryParts({ entry }: { entry: NonNullable<FigureExplanation['entry']> }) {
  const parts = [
    ['What it means', entry.what],
    ['Why it matters', entry.why_it_matters],
    ['Watch out', entry.watch_out],
  ] as const
  return parts.map(
    ([heading, text]) =>
      text && (
        <section key={heading}>
          <h4 className={PART_HEADING}>{heading}</h4>
          <p>{text}</p>
        </section>
      ),
  )
}
