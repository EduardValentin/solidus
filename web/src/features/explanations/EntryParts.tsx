import type { FigureExplanation } from '../../api/explanations.ts'
import { SectionHeading } from '../../ui/Panel.tsx'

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
          <div className="mt-4 mb-1">
            <SectionHeading as="h4" size="group" title={heading} />
          </div>
          <p>{text}</p>
        </section>
      ),
  )
}
