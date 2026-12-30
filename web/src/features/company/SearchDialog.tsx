import { useEffect, useRef, useState, type RefObject } from 'react'
import { useNavigate } from 'react-router'

import { useCompanySearch, type SearchMatch } from '../../api/companies.ts'
import { usePanelLines, type PanelLine } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field } from '../../ui/Field.tsx'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { State } from '../../ui/State.tsx'
import { Text } from '../../ui/Text.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { LoadProgress } from '../companies/LoadProgress.tsx'
import { useLoads, type Loads } from '../companies/useLoads.ts'
import { findLines } from './findLines.ts'
import type { PageTab } from './pageTabs.ts'

type Props = {
  ticker?: string
  tabs?: PageTab[]
  onChoose?: (line: PanelLine) => void
  onClose: () => void
  trigger: RefObject<HTMLButtonElement | null>
  loads?: Loads
}

export function SearchDialog({ ticker, tabs, onChoose, onClose, trigger, loads }: Props) {
  const navigate = useNavigate()
  const chosen = useRef(false)
  const input = useRef<HTMLInputElement>(null)
  const [all, showAll] = useState(false)
  const [text, setText] = useState('')
  const query = text.trim()
  const settled = useDebounced(query, 250)
  const companies = useCompanySearch(settled)
  const figures = usePanelLines(ticker ?? '')
  const lines = findLines(figures.data?.lines ?? [], query)
  const matches = query && settled === query ? companies.data ?? [] : []
  const pending = !!query && (query !== settled || companies.isLoading)
  const local = useLoads()
  const { load, loads: requests } = loads ?? local
  const [selected, select] = useState<SearchMatch>()
  const loading = selected && requests[selected.ticker]
  const submitted = useRef(false)

  function leave() {
    submitted.current = false
    chosen.current = true
    onClose()
  }

  function open(ticker: string) {
    leave()
    navigate('/companies/' + encodeURIComponent(ticker))
  }

  function chooseCompany(match: SearchMatch) {
    submitted.current = false
    if (match.loaded) return open(match.ticker)
    input.current?.focus()
    select(match)
    load(match)
  }

  function chooseFigure(line: PanelLine) {
    leave()
    onChoose?.(line)
  }

  const first = lines[0]
  const companyFirst = !first || matches[0]?.ticker === query.toUpperCase()
  const limit = !all && lines.length && matches.length ? 3 : Infinity

  function chooseFirst() {
    if (figures.isLoading || pending) {
      submitted.current = true
      return
    }
    submitted.current = false
    if (!companyFirst) chooseFigure(first)
    else if (matches[0]) chooseCompany(matches[0])
  }

  useEffect(() => {
    if (submitted.current) chooseFirst()
  })

  const companyResults = matches.length > 0 && (
    <section>
      <h3 className="mb-1 text-caption font-semibold text-accent">Companies</h3>
      <RecordList frame="plain">
        {matches.slice(0, companyFirst ? limit : Infinity).map((match) => (
          <ListRow
            key={match.ticker}
            density="compact"
            title={
              <>
                {match.ticker}
                <Text kind="note" className="absolute top-2 right-0">{match.loaded ? 'Open' : 'Load'}</Text>
              </>
            }
            detail={match.name}
            onChoose={() => chooseCompany(match)}
          />
        ))}
      </RecordList>
      {companyFirst && matches.length > limit && (
        <Button variant="plain" onClick={() => showAll(true)}>Show all companies</Button>
      )}
    </section>
  )
  const figureResults = lines.length > 0 && (
    <section>
      <h3 className="mb-1 text-caption font-semibold text-accent">Figures in {ticker}</h3>
      <RecordList frame="plain">
        {lines.slice(0, companyFirst ? Infinity : limit).map((line) => (
          <ListRow
            key={[line.panel_id, line.kind, line.key, line.row, line.label].join(' ')}
            density="compact"
            title={line.label}
            detail={[tabs?.find((tab) => tab.key === line.tab)?.label, line.label !== line.panel && line.panel].filter(Boolean).join(' · ')}
            onChoose={() => chooseFigure(line)}
          />
        ))}
      </RecordList>
      {!companyFirst && lines.length > limit && (
        <Button variant="plain" onClick={() => showAll(true)}>Show all figures</Button>
      )}
      {!!figures.data?.more && <Text kind="note" as="p">{figures.data.more} more lines are not searched.</Text>}
    </section>
  )

  const label = ticker ? 'Company, ticker or figure' : 'Company or ticker'
  return (
    <Dialog
      open
      initialFocus={input}
      finalFocus={() => chosen.current ? false : trigger.current}
      title={ticker ? 'Search companies and figures' : 'Search companies'}
      onClose={onClose}
    >
      <div className="grid min-h-60 content-start gap-4">
        <Field
          className="sticky top-0 z-10"
          ref={input}
          label={label}
          placeholder={label}
          hideLabel
          type="search"
          value={text}
          onChange={(event) => {
            submitted.current = false
            showAll(false)
            select(undefined)
            setText(event.target.value)
          }}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.nativeEvent.isComposing && !loading) {
              event.preventDefault()
              chooseFirst()
            }
          }}
        />
        {loading ? (
          <div className="grid gap-2">
            <h3 className="font-semibold">{loading.match.ticker} · {loading.match.name}</h3>
            <LoadProgress load={loading} onRetry={() => load(loading.match)} onDone={() => open(loading.match.ticker)} />
          </div>
        ) : (
          <>
            {!ticker && !query && <Text kind="support">Search US-listed companies by name or ticker. Select a company to open its financials.</Text>}
            {companyFirst ? companyResults : figureResults}
            {companyFirst ? figureResults : companyResults}
            {figures.error && !figures.data && <ReadFailure what="The figures" error={figures.error} onRetry={figures.refetch} />}
            {query && !pending && companies.error && (
              <ReadFailure what="Companies" error={companies.error} onRetry={() => {
                input.current?.focus()
                void companies.refetch()
              }} />
            )}
            {(pending || figures.isLoading) && <State kind="loading">Searching</State>}
            {query && !pending && !figures.isLoading && !matches.length && !lines.length && !companies.error && !figures.error && (
              <State kind="unmatched" action={<Button onClick={() => {
                setText('')
                input.current?.focus()
              }}>Clear search</Button>}>
                No matches for “{query}”.
              </State>
            )}
          </>
        )}
      </div>
    </Dialog>
  )
}
