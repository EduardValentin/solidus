import { Combine, Ellipsis, History, PenLine } from 'lucide-react'
import { useContext, useId, useLayoutEffect, useRef, useState } from 'react'

import type { Copy } from '../../api/notebook.ts'
import { Button, ButtonLink, IconButton } from '../../ui/Button.tsx'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { AnalysisText } from '../research/AnalysisText.tsx'
import { RenderText } from './RenderText.tsx'
import { Book } from './Notebook.tsx'
import { FoldPrompt, RevisionPreview } from './RevisionPreview.tsx'
import { Editor } from './Editor.tsx'
import { current, destination, excerpt, hasPanel, paragraphs, whole, type Passage } from './revisions.ts'
import { locate, readers } from './selection.ts'

type Props = { base: Copy; conversation?: Copy[]; ticker: string }

export function Reading({ base, conversation, ticker }: Props) {
  const book = useContext(Book)
  const owner = useId()
  const { job, picking, dismiss } = book?.editor ?? {}
  const source = job?.owner === owner
  const preview = (job?.destination ?? job?.owner) === owner
  const anchor = job?.destination ? job.target : job?.passage
  const involved = source || preview

  const section = base.key.startsWith('section:')
  const copy = book ? current(book.copies, base) : base
  const root = useRef<HTMLDivElement>(null)
  const [edit, setEdit] = useState<{ passage: Passage; action: string; revision: number }>()
  const [invalid, setInvalid] = useState(false)
  const revision = book?.edits.length ?? 0
  const outdated = job && (revision !== job.revision ||
    source && (base.original !== job.passage.copy.original ||
      job.group && JSON.stringify(conversation) !== JSON.stringify(job.conversation)) ||
    preview && anchor?.copy.original !== base.original)
  useLayoutEffect(() => {
    if (involved) return dismiss
  }, [involved, dismiss])
  useLayoutEffect(() => {
    if (outdated && !book?.save.isPending) dismiss?.()
  }, [outdated, book?.save.isPending, dismiss])
  useLayoutEffect(() => {
    const node = root.current
    if (!node || job) return
    readers.set(node, (range, action) => {
      const passage = locate(copy, range)
      setInvalid(!passage)
      if (passage) setEdit({ passage, action, revision })
    })
    return () => { readers.delete(node) }
  }, [copy, revision, job])
  if (!book) return <RenderText ticker={ticker} text={base.text} section={section} />
  const changed = copy.text !== base.text || copy.folds.length > 0
  const stale = copy === base && book.copies.has(base.key)
  const open = (passage: Passage, action = 'Edit') => setEdit({ passage, action, revision })
  const annotations = [...book.copies.values()].filter((item) => item.source === copy.key && item.text)
  const blocks = paragraphs(copy)
  const reviewing = preview && !picking && anchor && !outdated
  const entire = reviewing && anchor.start === 0 && anchor.end === copy.text.length
  const body = (start: number, end: number) => {
    const part = copy.text.slice(start, end)
    return paragraphs({ ...copy, text: part }).map((block) => {
      const passage = { copy, start: block.start + start, end: block.end + start }
      const text = excerpt(passage)
      const overlaps = (part: Passage) => part.copy.key === copy.key && part.start < passage.end && part.end > passage.start
      const selected = job && overlaps(job.passage)
      const eligible = job && picking && !selected && !hasPanel(text) && job.revision === revision
      if (reviewing && overlaps(anchor)) {
        if (passage.start > anchor.start) return null
        const last = blocks.find(part => part.start < anchor.end && part.end >= anchor.end)
        return <RevisionPreview key={passage.start} book={book} before={copy.text.slice(passage.start, anchor.start)}
          after={copy.text.slice(anchor.end, last?.end ?? passage.end)} />
      }
      return <div key={passage.start} className={'group/paragraph relative min-w-0' + (eligible ? ' min-h-11' : selected ? ' rounded-control bg-tint p-2' : '')}>
        <div inert={eligible || undefined} className={eligible ? 'py-2 pr-11 pl-3' : hasPanel(text) || selected ? undefined : 'pr-11'} data-offset={passage.start}>
          <RenderText {...{ ticker, text, section }} />
        </div>
        {eligible && <IconButton variant="target" icon={Combine} label={'Fold into ' + text}
          onClick={() => book.editor.begin({ ...job, target: passage, destination: owner })} />}
        {!job && !hasPanel(text) && <div className="absolute -top-2 right-0 medium:opacity-0 medium:group-hover/paragraph:opacity-100 medium:focus-within:opacity-100">
          <IconButton label="Edit paragraph" icon={Ellipsis} onClick={() => open(passage)} />
        </div>}
      </div>
    })
  }
  const content = entire ? <RevisionPreview book={book} /> : copy.folds.flatMap(({ start, end, label, destination: linked }, index) => {
    const prefix = body(copy.folds[index - 1]?.end ?? 0, start)
    return [...prefix, <div key={'fold' + start} className="border-l-2 border-accent pl-3">
      <Disclosure title={label} meta={paragraphs({ ...copy, text: copy.text.slice(start, end) }).length + ' ¶'}>
        <div className="grid gap-3">{body(start, end)}</div>
        {linked && <ButtonLink to={destination(ticker, linked)}>Open destination</ButtonLink>}
        {!job && <Button variant="plain" onClick={() => open({ copy, start, end }, 'Expand permanently')}>Expand permanently</Button>}
      </Disclosure>
    </div>]
  })
  return <div className="grid min-w-0 gap-2">
    {stale && <Notice tone="warn">The source changed. Your earlier revision is in Notebook history.</Notice>}
    {invalid && <Notice tone="warn">Select plain text within this passage or use Edit paragraph.</Notice>}
    <div ref={root} data-reading="" className={section ? 'grid min-w-0 gap-5' : 'grid min-w-0 gap-3'}>
      {content}
      {!entire && body(copy.folds.at(-1)?.end ?? 0, copy.text.length)}
    </div>
    {!job && <div className="flex flex-wrap items-center gap-1">
      {changed && <Button variant="plain" icon={History} onClick={() => open(whole(copy), 'History')}>
        {copy.text.trim() ? 'Personal revision' : 'Folded · View original'}
      </Button>}
      {blocks.length > 0 && <Button size="compact" variant="plain" icon={PenLine} onClick={() => open(whole(copy))}>
        {conversation ? 'Edit answer' : section ? 'Edit section' : 'Edit text'}
      </Button>}
    </div>}
    {source && picking && <FoldPrompt cancel={book.editor.dismiss} />}
    {annotations.length > 0 && <Disclosure title="Saved passages" meta={String(annotations.length)}>
      {annotations.map((item) => <div key={item.key} className="mb-3 grid gap-1 border-l-2 border-accent pl-3">
        <h4 className="text-caption font-semibold text-accent">{item.detail}</h4>
        <AnalysisText text={item.text} />
        {item.original !== item.text && <blockquote className="text-control text-secondary">{item.original}</blockquote>}
      </div>)}
    </Disclosure>}
    {edit && !job && <Editor owner={owner} {...edit} base={base} book={book} conversation={conversation} close={() => setEdit(undefined)} />}
  </div>
}
