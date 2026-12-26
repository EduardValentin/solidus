import type { ReactNode } from 'react'
import { Link, useLocation, useParams } from 'react-router'

import { useCompanies, type CompanyEntry } from '../../api/companies.ts'
import { isCall, type ResearchItem, type SectionItem } from '../../api/research.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { JudgeAgainDialog } from '../../features/research/JudgeAgainDialog.tsx'
import { JudgmentList } from '../../features/research/JudgmentList.tsx'
import { ResearchAnnouncer } from '../../features/research/ResearchAnnouncer.tsx'
import { ResearchAction } from '../../features/research/ResearchAction.tsx'
import { SectionView } from '../../features/research/SectionView.tsx'
import { useTitledResearch } from '../../features/research/useTitledResearch.ts'
import { Button } from '../../ui/Button.tsx'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { useRunViews } from '../company/useRunViews.tsx'
import { Contents } from './Contents.tsx'
import { useAddressedPart } from './useAddressedPart.ts'

export function ResearchPage() {
  const ticker = useParams().ticker!.toUpperCase()
  const { data, error, refetch } = useCompanies()
  const company = data?.find((each) => each.ticker === ticker)

  if (company?.loaded_at) return <Reading key={ticker} company={company} />

  return (
    <Narrow title={`${company?.name ?? ticker} research`}>
      {data ? (
        <Notice>
          {ticker} is not loaded. Add it on{' '}
          <Link to="/" className={linkStyle}>
            Companies
          </Link>
          , then read its research here.
        </Notice>
      ) : error ? (
        <Failure what="The company" error={error} retry={refetch} />
      ) : (
        <Notice>
          <Spinner label="Loading research" />
        </Notice>
      )}
    </Narrow>
  )
}

function Narrow({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mx-auto max-w-order">
      <PageHeading title={title} />
      {children}
    </div>
  )
}

function Reading({ company }: { company: CompanyEntry }) {
  const { ticker, name, depth } = company
  const { items, error, refetch } = useTitledResearch(ticker)
  const { views, follow } = useRunViews(ticker)
  const { search } = useLocation()
  const researched = depth !== 'loaded'
  const written = items?.some((item) => item.state !== 'missing') ?? false
  useAddressedPart(items !== undefined)

  return (
    <div className="mx-auto max-w-order desktop:max-w-[calc(var(--size-reading)+var(--size-search))]">
      <PageHeading
        title={`${name ?? ticker} research`}
        subtitle={ticker}
        action={
          items && (
            <div className="flex flex-wrap items-start gap-9">
              {written && (
                <Link to={{ search, hash: '#judgments' }} className={linkStyle}>
                  Judgments
                </Link>
              )}
              <Link to={`/companies/${ticker}/questions`} className={linkStyle}>
                Questions
              </Link>
              {written && <ResearchAction ticker={ticker} researched={researched} onStarted={follow} />}
              {written && researched && <JudgeAgainDialog ticker={ticker} items={items} onStarted={follow} />}
            </div>
          )
        }
      />
      {views}
      <ResearchAnnouncer items={items} />
      {!items ? (
        error ? (
          <Failure what="The research" error={error} retry={refetch} />
        ) : (
          <Notice>
            <Spinner label="Loading research" />
          </Notice>
        )
      ) : written ? (
        <Reports ticker={ticker} items={items} onStarted={follow} />
      ) : (
        <ResearchAction ticker={ticker} researched={false} onStarted={follow} />
      )}
    </div>
  )
}

function Reports({ ticker, items, onStarted }: { ticker: string; items: ResearchItem[]; onStarted: ReturnType<typeof useRunViews>['follow'] }) {
  const sections = items.filter((item): item is SectionItem => item.kind === 'section')
  const reports = sections.filter((section) => !isCall(section))
  const calls = sections.filter(isCall).toSorted((first, second) => second.item.localeCompare(first.item))

  return (
    <div className="items-start gap-20 desktop:grid desktop:grid-cols-[var(--size-tile)_minmax(0,1fr)]">
      <Contents reports={reports} calls={calls} />
      <div className="min-w-0">
        {[...reports, ...calls].map((section) => (
          <SectionView key={section.item} ticker={ticker} section={section} />
        ))}
        <JudgmentList ticker={ticker} items={items} onStarted={onStarted} />
      </div>
    </div>
  )
}

function Failure({ what, error, retry }: { what: string; error: Error; retry: () => void }) {
  return (
    <Notice role="alert" tone="concern">
      <p className="mb-8">
        {what} could not be read: {error.message}
      </p>
      <Button onClick={() => retry()}>Try again</Button>
    </Notice>
  )
}
