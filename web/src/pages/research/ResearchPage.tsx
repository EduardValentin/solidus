import { ArrowRight } from 'lucide-react'
import { useLocation, useParams } from 'react-router'

import { useCompany } from '../../api/companies.ts'
import { type ResearchItem, type SectionItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { sectionAnchor } from '../../features/research/anchors.ts'
import { JudgmentList } from '../../features/research/JudgmentList.tsx'
import { ResearchAction } from '../../features/research/ResearchAction.tsx'
import { ResearchAnnouncer } from '../../features/research/ResearchAnnouncer.tsx'
import { ResearchControls } from '../../features/research/ResearchControls.tsx'
import { openSection, readingOrder, sectionKey } from '../../features/research/sections.ts'
import { SectionView } from '../../features/research/SectionView.tsx'
import { useTitledResearch } from '../../features/research/useTitledResearch.ts'
import { Button, ButtonLink } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Reading } from '../../ui/Page.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { NavTabs } from '../../ui/Tabs.tsx'
import { useMediaQuery } from '../../ui/useMediaQuery.ts'
import { CompanyFrame } from '../company/CompanyFrame.tsx'
import { useRunViews } from '../company/useRunViews.tsx'
import { Contents, ContentsButton } from './Contents.tsx'
import { useAddressedPart } from './useAddressedPart.ts'

export function ResearchPage() {
  const ticker = useParams().ticker!.toUpperCase()
  return <Research key={ticker} ticker={ticker} />
}

function Research({ ticker }: { ticker: string }) {
  const { data: company, error: companyError } = useCompany(ticker)
  const { items, error, refetch } = useTitledResearch(ticker)
  const { views, follow } = useRunViews(ticker)
  const { hash } = useLocation()
  const judging = /^#judgment/.test(hash)
  const loaded = !!company?.loaded_at
  const researched = !!company && company.depth !== 'loaded'
  const written = items?.some((item) => item.state !== 'missing') ?? false
  useAddressedPart(items !== undefined && loaded)

  return (
    <CompanyFrame
      ticker={ticker}
      current="Research"
      onStarted={follow}
      controls={
        items &&
        loaded &&
        written && <ResearchControls {...{ ticker, items, researched, judging }} onStarted={follow} />
      }
    >
      <div className="grid min-w-0 gap-4">
        {views}
        <ResearchAnnouncer items={items} />
        {company && !loaded ? (
          <Notice action={<ButtonLink to="/">Companies</ButtonLink>}>{ticker} is not loaded.</Notice>
        ) : !items || !company ? (
          error ? (
            <Notice tone="concern" action={<Button onClick={() => refetch()}>Try again</Button>}>
              The research could not be read: {error.message}
            </Notice>
          ) : (
            !companyError && <Skeleton label="Loading research" lines={6} />
          )
        ) : written ? (
          <Written ticker={ticker} items={items} judging={judging} onStarted={follow} />
        ) : (
          <State kind="empty" action={<ResearchAction ticker={ticker} researched={false} onStarted={follow} />}>
            No research yet
          </State>
        )}
      </div>
    </CompanyFrame>
  )
}

type Props = { ticker: string; items: ResearchItem[]; judging: boolean; onStarted: (run: Run) => void }

function Written({ ticker, items, judging, onStarted }: Props) {
  const { hash, search } = useLocation()
  const beside = useMediaQuery('(min-width: 1001px)')
  const sections = readingOrder(items)
  const section = openSection(sections, hash, sectionAnchor)

  return (
    <>
      <div className="flex items-end gap-2">
        <div className="min-w-0 flex-1">
          <NavTabs
            label="Research views"
            value={judging ? 'judgments' : 'reports'}
            items={[
              { label: 'Reports', value: 'reports', to: { search } },
              { label: 'Judgments', value: 'judgments', to: { search, hash: '#judgments' } },
            ]}
          />
        </div>
        {!judging && !beside && <ContentsButton sections={sections} current={section} />}
      </div>
      {judging ? (
        <JudgmentList ticker={ticker} items={items} onStarted={onStarted} />
      ) : (
        <Reading contents={beside && <Contents sections={sections} current={section} />}>
          {section && <Report ticker={ticker} section={section} sections={sections} />}
        </Reading>
      )}
    </>
  )
}

function Report({ ticker, section, sections }: { ticker: string; section: SectionItem; sections: SectionItem[] }) {
  const { search } = useLocation()
  const next = sections.slice(sections.indexOf(section) + 1).find((each) => each.state !== 'missing')

  return (
    <div className="grid min-w-0 justify-items-start gap-6">
      <div className="w-full min-w-0">
        <SectionView key={section.item} ticker={ticker} section={section} />
      </div>
      {next && (
        <ButtonLink to={{ search, hash: `#${sectionAnchor(sectionKey(next))}` }} trailing={ArrowRight}>
          {next.title}
        </ButtonLink>
      )}
    </div>
  )
}
