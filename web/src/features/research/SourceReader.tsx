import { useRef, useState } from 'react'

import { useDocuments, useDocumentText } from '../../api/documents.ts'
import { calendarDay, sentence } from '../../ui/format.ts'
import { Dialog } from '../../ui/Dialog.tsx'
import { CiteButton, Prose } from '../../ui/Prose.tsx'
import { ReadFailure, ReadState } from '../../ui/ReadState.tsx'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { ShowMore } from '../../ui/ShowMore.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { Text } from '../../ui/Text.tsx'
import { documentsFor, type Citation } from './citations.ts'

/** A citation that opens the filing text saved for it. */
export function SourceReader({ citation, path }: { citation: Citation; path?: string }) {
  const [open, setOpen] = useState(false)
  return (
    <Dialog
      wide
      trigger={<CiteButton>{citation.text}</CiteButton>}
      open={open}
      title={sentence(citation.text)}
      onOpen={() => setOpen(true)}
      onClose={() => setOpen(false)}
    >
      {path ? (
        <FilingText company={citation.company} path={path} />
      ) : citation.file ? <Saved citation={citation} /> : <Unavailable />}
    </Dialog>
  )
}

function Unavailable() {
  return <State kind="unavailable">No saved filing text matches this citation.</State>
}

function documentName(path: string) {
  const [first = '', second] = path.replace(/\.md$/, '').split('/').slice(1)
  const year = /^annual-report-(\d{4})$/.exec(first)?.[1]
  if (year && second) return `${sentence(second.replace(/_/g, ' '))} ${year}`
  const dated = /^(.+?)-(\d{4}-\d{2}-\d{2})/.exec(first)
  return dated ? `${sentence(dated[1]!.replace(/-/g, ' '))}, ${calendarDay(dated[2]!)}` : first
}

function Saved({ citation }: { citation: Citation }) {
  const read = useDocuments(citation.company)
  return (
    <ReadState read={read} what="The saved filings">
      {(documents) => <Matched citation={citation} paths={documentsFor(citation, documents).map(({ path }) => path)} />}
    </ReadState>
  )
}

function Matched({ citation: { company, unknownSections }, paths }: { citation: Citation; paths: string[] }) {
  const [chosen, setChosen] = useState<string | null>(null)
  const path = chosen ?? paths[0]
  if (!path) return <Unavailable />
  return (
    <div className="grid min-w-0 gap-4">
      {unknownSections.length > 0 && (
        <Text kind="support" as="p">
          No saved section is named “{unknownSections.join('”, “')}”. These are the sections saved from that report.
        </Text>
      )}
      {paths.length > 1 ? (
        <div className="min-w-0 overflow-x-auto">
          <SegmentedControl
            label="Saved text"
            options={paths.map((value) => ({ value, label: documentName(value) }))}
            value={path}
            onChange={setChosen}
          />
        </div>
      ) : null}
      <FilingText key={path} company={company} path={path} />
    </div>
  )
}

function FilingText({ company, path }: { company: string; path: string }) {
  const read = useDocumentText(company, path)
  const text = useRef<HTMLDivElement>(null)
  const lines = read.data?.pages.flatMap((page) => page.lines)
  if (!lines) {
    return read.error ? (
      <ReadFailure what="The filing text" error={read.error} onRetry={read.refetch} />
    ) : (
      <Skeleton label="Loading the filing text" />
    )
  }
  return (
    <div className="grid min-w-0 justify-items-start gap-4">
      <div ref={text} tabIndex={-1} className="min-w-0">
        <Prose>
          {lines.map((line) =>
            line.text.trim() ? (
              <p key={line.line} className="whitespace-pre-wrap wrap-anywhere">
                {line.text}
                {line.cut && '… (line shortened)'}
              </p>
            ) : null,
          )}
        </Prose>
      </div>
      {read.error && <ReadFailure what="More of the filing" error={read.error} onRetry={read.fetchNextPage} retained />}
      <ShowMore
        more={!!read.hasNextPage}
        pending={read.isFetchingNextPage}
        target={text}
        onMore={() => void read.fetchNextPage()}
      >
        Show more text
      </ShowMore>
    </div>
  )
}
