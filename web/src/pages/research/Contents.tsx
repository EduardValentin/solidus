import { Link, useLocation } from 'react-router'

import type { SectionItem } from '../../api/research.ts'
import { sectionAnchor } from '../../features/research/anchors.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { linkStyle } from '../../ui/linkStyle.ts'
import { useMediaQuery } from '../../ui/useMediaQuery.ts'

const BESIDE_THE_TEXT = '(min-width: 1091px)'

const keyOf = ({ item }: SectionItem) => item.replace(/^section:/, '')

/** The reports and calls by name: beside the text on a wide screen, a closed jump list above it otherwise. */
export function Contents({ reports, calls }: { reports: SectionItem[]; calls: SectionItem[] }) {
  const beside = useMediaQuery(BESIDE_THE_TEXT)
  const { search } = useLocation()

  const link = (section: SectionItem, words: string) => (
    <Link key={section.item} to={{ search, hash: `#${sectionAnchor(keyOf(section))}` }} className={`${linkStyle} no-underline`}>
      {words}
    </Link>
  )

  return (
    <details
      id="contents"
      open={beside}
      className={`${boxStyle} scroll-mt-16 py-0 [@media(min-width:1091px)_and_(min-height:1091px)]:sticky [@media(min-width:1091px)_and_(min-height:1091px)]:top-14`}
    >
      <summary className="flex min-h-target cursor-pointer items-center font-heading">Contents</summary>
      <nav aria-label="Report contents" className="grid gap-4 pb-14 text-size-control">
        {reports.map((report) => link(report, report.title))}
        {calls.length > 0 && (
          <>
            <h3 className="mt-16 mb-4">Earnings calls</h3>
            <div className="grid grid-cols-2 gap-4">
              {calls.map((call) => link(call, keyOf(call).replace(/^calls\//, '').replace('Q', ' Q')))}
            </div>
          </>
        )}
      </nav>
    </details>
  )
}
