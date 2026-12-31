import { ExternalLink } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { useDocuments, useDocumentText, useDocumentView } from '../../api/documents.ts'
import { calendarDay, sentence } from '../../ui/format.ts'
import { Dialog } from '../../ui/Dialog.tsx'
import { CiteButton, Prose } from '../../ui/Prose.tsx'
import { ReadFailure, ReadState } from '../../ui/ReadState.tsx'
import { Select } from '../../ui/Field.tsx'
import { ShowMore } from '../../ui/ShowMore.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { Text } from '../../ui/Text.tsx'
import { documentsFor, statements, type Citation } from './citations.ts'
import { FiledStatement } from './FiledStatement.tsx'

export function SourceReader({ citation, path }: { citation: Citation; path?: string }) {
  const [open, setOpen] = useState(false)
  return (
    <Dialog
      wide="viewer"
      trigger={<CiteButton>{citation.text}</CiteButton>}
      open={open}
      title={sentence(citation.text)}
      headerContent={
        <span className="truncate text-heading font-semibold">
          {citation.company} · {sentence(citation.text.replace(/^annual reports? (\d{4}),.*$/i, 'Annual report $1'))}
        </span>
      }
      onOpen={() => setOpen(true)}
      onClose={() => setOpen(false)}
    >
      {path ? (
        <Viewer company={citation.company} paths={[path]} />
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
  if (read.data) {
    const matches = documentsFor(citation, read.data)
    if (!matches.length) return <Unavailable />
    const folders = matches.map(({ path }) => path.slice(0, path.lastIndexOf('/')))
    const others = read.data.filter(({ path }) => path.includes('/annual-report-') &&
      folders.includes(path.slice(0, path.lastIndexOf('/'))) && !matches.some((match) => match.path === path))
    return (
      <Viewer
        company={citation.company}
        paths={[...matches, ...others].map(({ path }) => path)}
        unknown={citation.unknownSections}
        initialStatement={citation.statement}
      />
    )
  }
  return <ReadState read={read} what="The saved filings">{() => null}</ReadState>
}

function FilingFrame({ file, section, title }: { file: string | Blob; section: string; title: string }) {
  const frame = useRef<HTMLIFrameElement>(null)
  useEffect(() => {
    const node = frame.current!
    const blob = typeof file === 'string' ? new Blob([file], { type: 'text/html;charset=utf-8' }) : file
    const url = URL.createObjectURL(blob)
    node.src = url + node.dataset.anchor
    return () => URL.revokeObjectURL(url)
  }, [file])
  useEffect(() => {
    const node = frame.current!
    const next = node.src.split('#')[0] + node.dataset.anchor
    if (node.src !== next) node.src = next
  }, [section])
  return (
    <iframe
      ref={frame}
      title={title}
      sandbox={typeof file === 'string' ? '' : undefined}
      data-anchor={section ? '#section-' + section : ''}
      className="min-h-0 w-full flex-1 border-0"
    />
  )
}

type ViewerProps = {
  company: string
  paths: string[]
  unknown?: string[]
  initialStatement?: keyof typeof statements
}

function Viewer({ company, paths, unknown = [], initialStatement }: ViewerProps) {
  const [chosen, setChosen] = useState(paths[0]!)
  const [selection, setMode] = useState<string>()
  const folder = chosen.slice(0, chosen.lastIndexOf('/'))
  const annual = /\/annual-report-\d{4}$/.test(folder)
  const source = annual ? paths.find((path) => path.startsWith(folder + '/'))! : chosen
  const read = useDocumentView(company, source)
  const year = read.data?.fiscal_year
  const mode = selection ?? (year && initialStatement ? initialStatement : 'document')
  const html = read.data?.html
  const url = read.data?.url?.match(/^https:\/\//i) ? read.data.url : null
  const pdf = read.data?.pdf
  const section = annual ? chosen.split('/').at(-1)!.replace(/\.md$/, '') : ''
  const original = html || pdf
  const statement = mode in statements ? mode as keyof typeof statements : null
  return (
    <div className="flex h-full flex-col">
      {(paths.length > 1 || url || year || original) && (
        <div className="inset-panel flex shrink-0 items-center gap-2 border-b border-rule bg-surface py-2">
          <Select label="Contents" hideLabel className="flex-1 medium:max-w-sm"
            value={mode === 'document' ? chosen : mode}
            onChange={(event) => {
              const next = event.target.value
              if (paths.includes(next)) {
                setChosen(next)
                setMode('document')
              } else setMode(next)
            }}>
            {paths.map((path) => <option key={path} value={path}>{annual || paths.length > 1 ? documentName(path) : pdf ? 'PDF' : 'Document'}</option>)}
            {year && <optgroup label={`Financial statements · FY${year}`}>
              {Object.entries(statements).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </optgroup>}
            {original && <option value="text">Saved text</option>}
          </Select>
          {url && <a className="hit inline-flex items-center gap-2 rounded-control px-2 py-2 text-control text-accent over:bg-hover"
            href={url} target="_blank" rel="noopener noreferrer">
            Original <ExternalLink size={16} aria-hidden />
          </a>}
        </div>
      )}
      {unknown.length > 0 && (
        <div className="inset-panel py-2">
          <Text kind="support" as="p">No saved section is named “{unknown.join('”, “')}”.</Text>
        </div>
      )}
      {read.isPending ? <Skeleton label="Loading the document" /> :
        statement && year ? <FiledStatement company={company} statement={statement} year={year} /> :
        mode === 'document' && original ? (
          <FilingFrame file={original} section={section} title={pdf ? 'PDF document' : documentName(chosen)} />
        ) :
        <div key={chosen} className="inset-panel mx-auto w-full max-w-3xl overflow-auto overscroll-contain py-4">
          {!original && <Text kind="support" as="p">Original unavailable. Showing saved text.</Text>}
          <FilingText company={company} path={chosen} />
        </div>}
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
