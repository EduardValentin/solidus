import { Combine, Sparkles } from 'lucide-react'
import { useLayoutEffect, useRef, useState, type ContextType } from 'react'

import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import type { Book } from './Notebook.tsx'
import { RenderText } from './RenderText.tsx'
import { excerpt } from './revisions.ts'
import { changes, isBlock } from './useRevision.ts'

type Library = NonNullable<ContextType<typeof Book>>

function useVisiblePanel(dismiss: () => void) {
  const panel = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const node = panel.current
    if (!node) return
    const observer = new MutationObserver(() => {
      if (node.closest('[hidden], details:not([open])')) dismiss()
    })
    for (let parent = node.parentElement; parent; parent = parent.parentElement) {
      observer.observe(parent, { attributeFilter: ['hidden', 'open'] })
    }
    return () => observer.disconnect()
  }, [dismiss])
  return panel
}

export function FoldPrompt({ cancel }: { cancel: () => void }) {
  const panel = useVisiblePanel(cancel)
  useLayoutEffect(() => {
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault()
        event.stopPropagation()
        cancel()
      }
    }
    panel.current?.querySelector('button')?.focus({ preventScroll: true })
    window.addEventListener('keydown', escape, true)
    return () => window.removeEventListener('keydown', escape, true)
  }, [cancel, panel])
  return <div ref={panel} className="fixed inset-x-3 bottom-6 z-50 mx-auto flex max-w-pinned items-center gap-3 rounded-panel border border-accent bg-surface p-3 text-control shadow-floating">
    <Combine aria-hidden size={20} className="shrink-0 text-accent" />
    <p role="status" className="flex-1">Choose a paragraph to preview the merge</p>
    <Button onClick={cancel}>Cancel</Button>
  </div>
}

export function RevisionPreview({ book, before = '', after = '' }: { book: Library; before?: string; after?: string }) {
  const { editor, ticker, save, read } = book
  const { job, pending, result, failed, warning, evidence, error, dismiss, begin } = editor
  const [compare, setCompare] = useState(false)
  const panel = useVisiblePanel(dismiss)
  useLayoutEffect(() => {
    panel.current?.focus({ preventScroll: true })
    panel.current?.scrollIntoView?.({ block: 'nearest' })
  }, [panel])
  if (!job) return null
  const { action, passage, revision } = job
  const blocked = revision !== book.edits.length || !read.data
  const original = excerpt(job.destination && job.target ? job.target : passage)
  const section = (job.target ?? passage).copy.key.startsWith('section:')
  const standalone = job.target || job.group || action === 'Glossary' || action === 'Takeaway'
  const ready = result && !warning && !blocked && !pending
  return <div ref={panel} tabIndex={-1} className="grid min-w-0 scroll-my-24 gap-3 rounded-panel border border-accent/40 bg-surface p-4 wrap-anywhere">
    <div role="status" className="flex items-center gap-2 text-control font-semibold text-accent">
      <Sparkles aria-hidden size={18} className={pending ? 'motion-safe:animate-pulse' : undefined} />
      {action} · {pending ? 'Agent working…' : ready ? 'Proposed revision' : 'Review needed'}
    </div>
    {pending && <blockquote className="line-clamp-3 border-l-2 border-accent pl-3 text-control text-secondary">{original}</blockquote>}
    {!pending && !ready && <blockquote className="text-control text-secondary">{original}</blockquote>}
    <Refusal error={read.error ?? save.error ?? error} />
    {blocked && <Notice tone="warn">The notebook or source changed. Reopen the passage.</Notice>}
    {(warning || failed) && <Notice tone="loss">{warning || failed}</Notice>}
    {ready && <>
      {isBlock(action) ? <>
        {before.trim() && <RenderText ticker={ticker} text={before} section={section} />}
        <RenderText ticker={ticker} text={result} section={section} />
        {after.trim() && <RenderText ticker={ticker} text={after} section={section} />}
      </> : <RenderText ticker={ticker} text={standalone ? result : before + result + after} section={section} />}
      <p className="text-caption text-secondary">{job.target || job.group ? 'Check both passages for conflicting claims, periods and estimates.' : 'Check the meaning and sources before accepting.'}</p>
      {compare && <blockquote className="border-l-2 border-edge pl-3 text-control whitespace-pre-wrap text-secondary">{evidence}</blockquote>}
    </>}
    <div className="grid grid-cols-2 gap-2 medium:flex medium:flex-wrap">
      {ready && <>
        <Button variant="primary" pending={save.isPending} onClick={() =>
          save.mutate({ revision, change: { action, copies: changes(job, result) } }, { onSuccess: dismiss })}>Accept</Button>
        <Button onClick={() => setCompare(!compare)}>{compare ? 'Hide comparison' : 'Compare'}</Button>
      </>}
      {!pending && !blocked && <Button unavailable={save.isPending} onClick={() => begin(job)}>Try again</Button>}
      <Button className={pending ? 'col-span-2' : undefined} variant="plain" unavailable={save.isPending} onClick={dismiss}>{pending ? 'Close · Run continues' : 'Discard'}</Button>
    </div>
  </div>
}
