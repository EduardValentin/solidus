import { useRef, useState, type KeyboardEvent } from 'react'

import { usePanelLines, type PanelLine } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { TextField } from '../../ui/TextField.tsx'
import { findLines } from './findLines.ts'
import type { PageTab } from './pageTabs.ts'

const TITLE = 'Find a figure'

type Props = { ticker: string; tabs: PageTab[]; onChoose: (line: PanelLine) => void }

/** The button at the end of the bar of tabs, and the search over every tab's panels, series and table rows. */
export function FindFigure({ ticker, tabs, onChoose }: Props) {
  const chosen = useRef(false)
  const search = useRef<HTMLInputElement>(null)
  const [open, setOpen] = useState(false)

  return (
    <>
      <Button
        variant="plain"
        aria-haspopup="dialog"
        onClick={() => {
          chosen.current = false
          setOpen(true)
        }}
        className="px-5 text-size-note text-accent focus-visible:[outline-offset:calc(-1*var(--size-focus))] desktop:px-12 desktop:text-size-control max-[800px]:px-2 max-[800px]:text-size-caption max-[800px]:leading-title"
      >
        {TITLE}
      </Button>
      {open && (
        <Dialog
          open
          initialFocus={search}
          finalFocus={() => !chosen.current}
          title={TITLE}
          onClose={() => setOpen(false)}
        >
          <Search
            input={search}
            ticker={ticker}
            tabs={tabs}
            onChoose={(line) => {
              chosen.current = true
              setOpen(false)
              onChoose(line)
            }}
          />
        </Dialog>
      )}
    </>
  )
}

function Search({ ticker, tabs, onChoose, input }: Props & { input: React.RefObject<HTMLInputElement | null> }) {
  const { data, error, refetch } = usePanelLines(ticker)
  const [query, setQuery] = useState('')
  const results = findLines(data?.lines ?? [], query)
  const tabLabel = (line: PanelLine) => tabs.find((tab) => tab.key === line.tab)?.label

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Enter' && results[0]) {
      event.preventDefault()
      onChoose(results[0])
    }
  }

  return (
    <>
      <TextField
        ref={input}
        label="Figure name"
        hideLabel
        type="search"
        placeholder="Try debt, dividends or earnings"
        className="w-full"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        onKeyDown={onKeyDown}
      />
      {error && !data ? (
        <Notice role="alert" tone="concern">
          <p className="mb-8">The figures could not be listed: {error.message}</p>
          <Button onClick={() => refetch()}>Try again</Button>
        </Notice>
      ) : !data ? (
        <Spinner label="Loading figures" />
      ) : (
        <>
          <p role="status" className="my-8 text-size-note text-muted">
            {results.length === 0 ? 'No matching figure.' : ''}
          </p>
          <ul className="m-0 list-none p-0">
            {results.map((line) => (
              <li key={`${line.panel_id} ${line.kind} ${line.key} ${line.row} ${line.label}`}>
                <button
                  type="button"
                  onClick={() => onChoose(line)}
                  className="flex w-full items-center justify-between gap-12 border-b border-border px-6 py-12 text-left font-label hover:bg-hover"
                >
                  <span>{line.label}</span>{' '}
                  <span className="text-right text-size-caption font-body text-muted">
                    {tabLabel(line)}
                    {line.label !== line.panel && ` · ${line.panel}`}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {data.more > 0 && <p className="text-size-caption text-muted">{data.more} more lines are not searched.</p>}
        </>
      )}
    </>
  )
}
