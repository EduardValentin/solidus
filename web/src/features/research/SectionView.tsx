import type { SectionItem } from '../../api/research.ts'
import { Text } from '../../ui/Text.tsx'
import { SectionHeading } from '../../ui/Panel.tsx'
import { sectionAnchor } from './anchors.ts'
import { RenewalMark } from './RenewalMark.tsx'
import { Reading } from '../reading/Reading.tsx'
import { original } from '../reading/revisions.ts'
import { sectionKey } from './sections.ts'
import { StateMark } from './StateMark.tsx'
import { WithheldSection } from './WithheldSection.tsx'

/** One section of the research: its title, period and state, and what its state lets be read. */
export function SectionView({ ticker, section }: { ticker: string; section: SectionItem }) {
  const { title, state, text, rests_on, needs_renewal } = section

  return (
    <div id={sectionAnchor(sectionKey(section))} data-report="" tabIndex={-1} className="grid min-w-0 gap-4 focus:outline-none">
      <div className="grid gap-2">
        <SectionHeading size="subject" title={title} />
        <div className="flex flex-wrap items-center gap-3">
          {rests_on && !needs_renewal && state !== 'missing' && <Text kind="support">{rests_on}</Text>}
          <StateMark state={state} />
          {needs_renewal && <RenewalMark restsOn={rests_on} />}
        </div>
      </div>
      {state === 'passed' && text && <Reading key={section.item} ticker={ticker} base={original(section.item, title, text)} />}
      {state === 'has_findings' && <WithheldSection section={section} />}
    </div>
  )
}
