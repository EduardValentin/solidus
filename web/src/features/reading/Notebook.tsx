import { useRevision } from './useRevision.ts'
import { BookMarked, Undo2 } from 'lucide-react'
import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'

import { useNotebook, type Copy, type Edit } from '../../api/notebook.ts'
import { Button, ButtonLink, IconButton } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field, Select } from '../../ui/Field.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { AnalysisText } from '../research/AnalysisText.tsx'
import { destination, latest, marks } from './revisions.ts'

const empty: Edit[] = []

function useBook(ticker: string) {
  const { read, save } = useNotebook(ticker)
  const edits = read.data?.edits ?? empty
  const copies = useMemo(() => latest(edits), [edits])
  return { ticker, read, save, edits, copies, editor: useRevision(ticker) }
}

export const Book = createContext<ReturnType<typeof useBook> | null>(null)

export function Notebook({ ticker, children }: { ticker: string; children: ReactNode }) {
  return <Book value={useBook(ticker)}>{children}</Book>
}

export function NotebookButton() {
  const book = useContext(Book)
  const [open, setOpen] = useState(false)
  if (!book) return null
  return <>
    <IconButton label="Company notebook" icon={BookMarked} onClick={() => setOpen(true)} />
    {open && <Collection book={book} close={() => setOpen(false)} />}
  </>
}

type Library = NonNullable<ReturnType<typeof useBook>>

function Collection({ book, close }: { book: Library; close: () => void }) {
  const { ticker, edits, copies, read, save } = book
  const [filter, setFilter] = useState('All saved')
  const [query, setQuery] = useState('')
  const entries = [...copies.values()].reverse().filter((copy) => copy.key.startsWith('mark:') && copy.text)
  const matches = (copy: Copy) => [copy.title, copy.text, copy.original].join(' ').toLowerCase().includes(query.trim().toLowerCase())
  const shown = entries.filter((copy) => (filter === 'All saved' || filter === copy.detail) && matches(copy))
  const history = filter === 'History'
  function undo(edit: Edit, index: number) {
    const before = latest(edits.slice(0, index))
    const restored = edit.copies.map((copy) => before.get(copy.key) ??
      { ...copy, text: copy.key.startsWith('mark:') || copy.key.startsWith('archive:') ? '' : copy.original, folds: [] })
    save.mutate({ revision: edits.length, change: { action: 'Undo', copies: restored } })
  }
  return <Dialog open title={ticker + ' · Notebook'} onClose={close} pending={save.isPending}>
    <div className="grid min-w-0 gap-4">
      <div className="grid gap-3 medium:grid-cols-2">
        <Field type="search" label="Search notebook" value={query} onChange={(event) => setQuery(event.target.value)} />
        <Select label="Show" value={filter} onChange={(event) => setFilter(event.target.value)}>
          {['All saved', ...marks, 'History'].map((name) => <option key={name}>{name}</option>)}
        </Select>
      </div>
      <Refusal error={read.error ?? save.error} />
      {read.isPending ? <p role="status">Loading notebook…</p> : history ? <>
        {!edits.length && <p>No revisions yet.</p>}
        {edits.map((edit, index) => edit.copies.some(matches) && <article key={index} className="grid gap-3 border-t border-rule pt-3">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold">{index + 1} · {edit.action}</h3>
            {edit.copies.every((copy) => copies.get(copy.key) === copy) &&
              <Button variant="plain" icon={Undo2} unavailable={save.isPending} onClick={() => undo(edit, index)}>Undo</Button>}
          </div>
          {edit.copies.map((copy) => <div key={copy.key} className="grid gap-1 wrap-anywhere">
            <strong className="text-control">{copy.title}</strong>
            <p className="whitespace-pre-wrap">{copy.text || 'Removed from reading view'}</p>
          </div>)}
        </article>).reverse()}
      </> : <>
        {!shown.length && <p className="text-secondary">{entries.length ? 'No matching passages.' : 'Select a passage to pin an insight, add a note or save a question.'}</p>}
        {shown.map((entry) => <article key={entry.key} className="grid min-w-0 gap-2 border-t border-rule pt-4 wrap-anywhere">
          <span className="text-caption font-semibold text-accent">{entry.detail}</span>
          <AnalysisText text={entry.text} />
          {entry.text !== entry.original && <blockquote className="border-l-2 border-edge pl-3 text-control text-secondary">{entry.original}</blockquote>}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <ButtonLink variant="plain" to={destination(ticker, entry.source)} onClick={close}><span className="truncate">{entry.title}</span></ButtonLink>
            <Button unavailable={save.isPending} onClick={() => save.mutate({ revision: edits.length,
              change: { action: 'Remove', copies: [{ ...entry, text: '' }] } })}>
              {['Verify', 'Revisit', 'Open question'].includes(entry.detail) ? 'Resolve' : 'Remove'}
            </Button>
          </div>
        </article>)}
      </>}
    </div>
  </Dialog>
}
