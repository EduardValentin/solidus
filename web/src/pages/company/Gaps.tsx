import type { CompanyStatus } from '../../api/companies.ts'
import { Badge } from '../../ui/Badge.tsx'

type Found = NonNullable<CompanyStatus['gaps']>

/** What is missing from a company's figures: one sentence, or a count that opens into the whole list. */
export function Gaps({ gaps }: { gaps: CompanyStatus['gaps'] }) {
  const sentences = gaps ? gapSentences(gaps) : []
  if (!gaps || sentences.length === 0) return null
  const badge = (
    <Badge tone="watch" symbol="△">
      Gaps
    </Badge>
  )

  if (sentences.length === 1) {
    return (
      <>
        {badge}
        <p className="my-4 text-muted">{sentences[0]}</p>
      </>
    )
  }

  return (
    <details className="group">
      <summary className="flex flex-wrap items-center gap-14 rounded-control after:ml-auto after:text-size-brand after:text-accent after:content-['+'] hover:bg-hover hover:text-focus group-open:after:content-['−']">
        {badge}
        <span>{countWords(gaps)}</span>
      </summary>
      <ul className="m-0 list-none p-0 text-muted">
        {sentences.map((sentence) => (
          <li key={sentence} className="my-4">
            {sentence}
          </li>
        ))}
      </ul>
    </details>
  )
}

function countWords({ line_items, breakdowns }: Found) {
  const counted = (count: number, thing: string) => (count === 0 ? [] : [`${count} ${thing}${count === 1 ? '' : 's'}`])
  return `${[...counted(line_items.length, 'line item'), ...counted(breakdowns.length, 'revenue breakdown')].join(' and ')} have gaps.`
}

/** Consecutive years as one range, such as `FY2017 – FY2019, FY2026`. */
function yearRanges(years: number[]) {
  const ranges: [number, number][] = []
  for (const year of years) {
    const last = ranges.at(-1)
    if (last?.[1] === year - 1) last[1] = year
    else ranges.push([year, year])
  }
  return ranges.map(([from, to]) => (from === to ? `FY${from}` : `FY${from} – FY${to}`)).join(', ')
}

function gapSentences({ line_items, breakdowns }: Found) {
  const lines = line_items.map(({ label, problem, fiscal_years }) => {
    const years = yearRanges(fiscal_years)
    return `${label}: ${problem}${years && ` (${years})`}`
  })
  const kinds = breakdowns.map((name) => (name === 'channels' ? 'sales channel' : name.replace(/s$/, '')))
  return [...lines, ...kinds.map((kind) => `No revenue breakdown by ${kind}`)]
}
