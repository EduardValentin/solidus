import { useId } from 'react'
import { Link } from 'react-router'

import type { ResearchItem, SectionItem } from '../../api/research.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { sectionAnchor } from './anchors.ts'
import { LISTED_LINK } from './listedLink.ts'
import { RenewalMark } from './RenewalMark.tsx'
import { isCall } from './SectionView.tsx'
import { StateMark } from './StateMark.tsx'

/** Each report by name with its state, and one line for the calls. */
export function ReportLinks({ ticker, items }: { ticker: string; items: ResearchItem[] }) {
  const headingId = useId()
  const sections = items.filter((item): item is SectionItem => item.kind === 'section')
  const calls = sections.filter(isCall).toSorted((first, second) => second.item.localeCompare(first.item))
  const stale = calls.find((call) => call.needs_renewal)

  const to = (section: SectionItem) => ({
    pathname: `/companies/${ticker}/research`,
    hash: `#${sectionAnchor(section.item.replace(/^section:/, ''))}`,
  })

  return (
    <div className={boxStyle}>
      <h3 id={headingId} className="m-0">
        Reports
      </h3>
      <ul aria-labelledby={headingId} className="m-0 list-none p-0">
        {sections
          .filter((section) => !isCall(section))
          .map((report) => (
            <li key={report.item} className="border-b border-border last:border-0">
              <Link to={to(report)} className={LISTED_LINK}>
                <span className="text-accent">{report.title}</span>
                <span className="flex flex-wrap justify-end gap-4">
                  <StateMark state={report.state} />
                  {report.needs_renewal && <RenewalMark restsOn={report.rests_on} />}
                </span>
              </Link>
            </li>
          ))}
        {calls.length > 0 && (
          <li>
            <Link to={to(calls[0]!)} className={LISTED_LINK}>
              <span className="text-accent">
                Earnings calls · {calls.length} {calls.length === 1 ? 'quarter' : 'quarters'} →
              </span>
              {stale && <RenewalMark restsOn={stale.rests_on} />}
            </Link>
          </li>
        )}
      </ul>
    </div>
  )
}
