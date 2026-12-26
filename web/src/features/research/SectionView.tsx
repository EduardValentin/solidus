import { Link, useLocation } from 'react-router'

import type { SectionItem } from '../../api/research.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { linkStyle } from '../../ui/linkStyle.ts'
import { sectionAnchor } from './anchors.ts'
import { RenewalMark } from './RenewalMark.tsx'
import { SectionProse } from './SectionProse.tsx'
import { StateMark } from './StateMark.tsx'
import { WithheldSection } from './WithheldSection.tsx'

export const isCall = (section: SectionItem) => section.item.startsWith('section:calls/')

/** One section of the research: its title, period and state, and what its state lets be read. */
export function SectionView({ ticker, section }: { ticker: string; section: SectionItem }) {
  const { item, title, state, text, rests_on, needs_renewal } = section
  const { search } = useLocation()
  // Keeps an unwritten call to one row where there is room for it.
  const inOneRow = state === 'missing' && isCall(section)

  return (
    <article
      id={sectionAnchor(item.replace(/^section:/, ''))}
      tabIndex={-1}
      className={`${boxStyle} scroll-mt-16 target:border-accent ${inOneRow ? 'flex flex-wrap items-center justify-between gap-9 py-10' : ''}`}
    >
      <h2 className={`m-0 ${inOneRow ? 'text-size-heading' : 'text-size-brand leading-title'}`}>{title}</h2>
      <div className={`flex flex-wrap items-center gap-9 ${inOneRow ? '' : 'mt-8'}`}>
        {rests_on && !needs_renewal && state !== 'missing' && <span className="text-size-note text-muted">{rests_on}</span>}
        <StateMark state={state} />
        {needs_renewal && <RenewalMark restsOn={rests_on} />}
      </div>
      {state === 'passed' && text && <SectionProse ticker={ticker} text={text} />}
      {state === 'has_findings' && <WithheldSection section={section} />}
      {state !== 'missing' && (
        <div className="flex justify-end text-size-note">
          <Link to={{ search, hash: '#contents' }} className={linkStyle}>
            Contents ↑
          </Link>
        </div>
      )}
    </article>
  )
}
