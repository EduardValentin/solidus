import { ArrowRight } from 'lucide-react'

import { isCall, type ResearchItem, type SectionItem } from '../../api/research.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { ListRow } from '../../ui/ListRow.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { RecordList } from '../../ui/RecordList.tsx'
import { sectionAnchor } from './anchors.ts'
import { RenewalMark } from './RenewalMark.tsx'
import { StateMark } from './StateMark.tsx'
import { newestCallsFirst, sectionKey } from './sections.ts'

/** Each report by name with its state, and one line for the calls. */
export function ReportLinks({ ticker, items }: { ticker: string; items: ResearchItem[] }) {
  const sections = items.filter((item): item is SectionItem => item.kind === 'section')
  const calls = newestCallsFirst(sections.filter(isCall))
  const stale = calls.find((call) => call.needs_renewal)
  const page = `/companies/${ticker}/research`
  const to = (section: SectionItem) => ({ pathname: page, hash: `#${sectionAnchor(sectionKey(section))}` })

  return (
    <Panel
      title="Reports"
      as="h3"
      inset="flush"
      actions={
        <ButtonLink to={page} variant="plain" trailing={ArrowRight}>
          Read research
        </ButtonLink>
      }
    >
      <RecordList bare aria-label="Reports">
        {sections
          .filter((section) => !isCall(section))
          .map((report) => (
            <ListRow
              density="compact"
              key={report.item}
              to={to(report)}
              title={report.title}
              trailing={
                <span className="flex flex-wrap items-center justify-end gap-x-3 gap-y-1">
                  <StateMark state={report.state} />
                  {report.needs_renewal && <RenewalMark restsOn={report.rests_on} />}
                </span>
              }
            />
          ))}
        {calls.length > 0 && (
          <ListRow
            density="compact"
            to={to(calls[0]!)}
            title={`Earnings calls · ${calls.length} ${calls.length === 1 ? 'quarter' : 'quarters'}`}
            trailing={stale && <RenewalMark restsOn={stale.rests_on} />}
          />
        )}
      </RecordList>
    </Panel>
  )
}
