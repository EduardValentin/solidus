import { Text } from '../../ui/Text.tsx'
import { useEffect, useRef, useState, type KeyboardEvent } from 'react'

import { usePanelLines, type PanelLine } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { Field } from '../../ui/Field.tsx'
import { findLines } from './findLines.ts'
import type { PageTab } from './pageTabs.ts'

const TITLE = 'Find a figure'

type Props = { ticker: string; tabs: PageTab[]; onChoose: (line: PanelLine) => void }

export function FigureDialog({
  ticker,
  tabs,
  onChoose,
  onClose,
  trigger,
}: Props & { onClose: () => void; trigger: React.RefObject<HTMLButtonElement | null> }) {
  const chosen = useRef(false)
  const search = useRef<HTMLInputElement>(null)
  return (
    <Dialog
      open
      initialFocus={search}
      finalFocus={() => (chosen.current ? false : trigger.current)}
      title={TITLE}
      onClose={onClose}
    >
      <Search
        input={search}
        ticker={ticker}
        tabs={tabs}
        onChoose={(line) => {
          chosen.current = true
          onClose()
          onChoose(line)
        }}
      />
    </Dialog>
  )
}

function Search({ ticker, tabs, onChoose, input }: Props & { input: React.RefObject<HTMLInputElement | null> }) {
  const { data, error, refetch } = usePanelLines(ticker)
  const [query, setQuery] = useState('')
  const results = findLines(data?.lines ?? [], query)
  const tabLabel = (line: PanelLine) => tabs.find((tab) => tab.key === line.tab)?.label

  const submitted = useRef(false)
  const first = results[0]
  useEffect(() => {
    if (!submitted.current || (!data && !error)) return
    submitted.current = false
    if (first) onChoose(first)
  }, [data, error, first, onChoose])

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key !== 'Enter' || event.nativeEvent.isComposing) return
    event.preventDefault()
    if (first) onChoose(first)
    else if (!data && !error) submitted.current = true
  }

  return (
    <>
      <Field
        ref={input}
        label="Figure name"
        hideLabel
        type="search"
        className="w-full"
        value={query}
        onChange={(event) => {
          submitted.current = false
          setQuery(event.target.value)
        }}
        onKeyDown={onKeyDown}
      />
      {error && !data ? (
        <Notice role="alert" tone="loss">
          <p className="mb-2">The figures could not be listed: {error.message}</p>
          <Button onClick={() => refetch()}>Try again</Button>
        </Notice>
      ) : !data ? (
        <Skeleton label="Loading figures" />
      ) : (
        <>
          {results.length === 0 && (
            <State
              kind="unmatched"
              action={
                <Button
                  onClick={() => {
                    setQuery('')
                    input.current?.focus()
                  }}
                >
                  Clear search
                </Button>
              }
            >
              No matching figure{query && ' for “' + query + '”'}.
            </State>
          )}
          <RecordList frame="plain" className="mt-2">
            {results.map((line) => (
              <ListRow
                key={[line.panel_id, line.kind, line.key, line.row, line.label].join(' ')}
                title={line.label}
                detail={[tabLabel(line), line.label !== line.panel && line.panel].filter(Boolean).join(' · ')}
                onChoose={() => onChoose(line)}
              />
            ))}
          </RecordList>
          {data.more > 0 && <Text kind="note" as="p">{data.more} more lines are not searched.</Text>}
        </>
      )}
    </>
  )
}
