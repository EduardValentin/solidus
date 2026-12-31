import { BookOpen, Bookmark, ChevronRight, Combine, History, List, MessageCircle, NotebookPen, Sparkles, Table2, Flag, CircleHelp, BookMarked, CheckCheck, StickyNote } from 'lucide-react'
import { useContext, useState, type ContextType } from 'react'

import { useEditorialRun, type Copy } from '../../api/notebook.ts'
import { isActive, useStartRun } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { Field } from '../../ui/Field.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { QuoteAnswer } from '../thread/SelectionAction.tsx'
import { Workspace } from '../company/workspace.ts'
import { Book } from './Notebook.tsx'
import { RenderText } from './RenderText.tsx'
import { complex, current, excerpt, hasPanel, integrate, marks, original, refusal, replace, type Passage } from './revisions.ts'
import { Targets } from './Targets.tsx'

type Props = {
  book: NonNullable<ContextType<typeof Book>>
  base: Copy
  conversation?: Copy[]
  passage: Passage
  action: string
  revision: number
  close: () => void
}

export function Editor({ book, base, conversation, passage, action: initial, revision, close }: Props) {
  const { ticker, copies, edits, save, read } = book
  const desk = useContext(Workspace)
  const quote = useContext(QuoteAnswer)
  const { copy, start, end } = passage
  const [snapshot] = useState(conversation)
  const [action, setAction] = useState(initial)
  const [target, setTarget] = useState<Passage>()
  const [note, setNote] = useState('')
  const [compare, setCompare] = useState(false)
  const startRun = useStartRun()
  const run = useEditorialRun(startRun.data?.id)
  const pending = startRun.isPending || !!run.data && isActive(run.data)
  const text = excerpt(passage)
  const promote = action === 'Promote to research'
  const consolidate = action === 'Consolidate conversation'
  const merging = action === 'Fold into' || promote
  const group = conversation?.map((answer) => current(copies, answer)).filter((answer) => answer.text.trim()) ?? []
  const sources = consolidate ? group.map((answer) => answer.text) : [text]
  if (target) sources.push(excerpt(target))
  const evidence = sources.join('\n\n')
  const result = run.data?.status === 'completed' ? run.data.result?.trim() ?? '' : undefined
  const warning = result !== undefined ? refusal(action, evidence, result) : undefined
  const whole = start === 0 && end === copy.text.length
  const title = whole ? conversation ? 'Answer' : 'Reading tools' : 'Selected passage'
  const blocked = revision !== edits.length || base.original !== copy.original || !read.data ||
    (consolidate && JSON.stringify(snapshot) !== JSON.stringify(conversation))
  const question = copy.key.split(':')[2]
  const personal = marks.includes(action) && action !== 'Glossary'
  const manual = personal || action === 'Rename question'
  const needsText = ['Rename question', 'Personal note'].includes(action)
  const versions = edits.flatMap((edit, index) => edit.copies.filter((entry) => entry.key === copy.key)
    .map((entry) => ({ entry, label: (index + 1) + ' · ' + edit.action }))).reverse()
  function commit(changes: Copy[], name = action) {
    if (save.isPending || blocked) return
    save.mutate({ revision, change: { action: name, copies: changes } }, { onSuccess: close })
  }
  function mark(value: string) {
    return { ...original('mark:' + crypto.randomUUID(), copy.title, text, copy.key), detail: action, text: value }
  }
  function accept(value: string) {
    if (action === 'Rename question') return commit([{ ...original('title:' + question, base.title, conversation![0].title), text: value }])
    if (marks.includes(action)) return commit([mark(value)])
    if (action === 'Takeaway') {
      const folds = copy.folds.filter((fold) => fold.end <= start || fold.start >= end)
      return commit([{ ...copy, folds: [...folds, { start, end, label: value }].sort((a, b) => a.start - b.start) }])
    }
    if (consolidate) return commit(group.map((answer, index) => ({ ...answer, folds: [], text: index === 0 ? value : '' })))
    if (target) {
      return commit(integrate(passage, target, value, promote))
    }
    const block = ['Table', 'Bullets', 'Short paragraphs'].includes(action)
    commit([replace(passage, block ? '\n\n' + value + '\n\n' : value)])
  }
  function generate() {
    if (pending) return
    startRun.mutate({ company: ticker, kind: 'single_agent', request: {
      agent: complex.includes(action) ? 'research-editor' : 'prose-editor',
      input: JSON.stringify({ action,
        passages: sources, context: consolidate ? group.map((answer) => answer.title) :
          { before: copy.text.slice(Math.max(0, start - 500), start), after: copy.text.slice(end, end + 500) } }),
    } })
  }
  const editing = action === 'Edit'
  const direct = (label: string, icon = ChevronRight, name = label) =>
    <Button key={label} icon={icon} variant="plain" onClick={() => setAction(name)}>{label}</Button>
  const questionLevel = conversation && whole
  const panel = hasPanel(text)
  const manualTakeaway = action === 'Takeaway' && !startRun.data && !pending
  return <Dialog open title={editing ? title : action} onClose={close} pending={save.isPending}>
    <div className="grid min-w-0 gap-4 wrap-anywhere">
      <Refusal error={read.error ?? save.error ?? startRun.error ?? run.error} />
      {blocked ? <Notice tone="warn">Reopen the passage after your notebook and source are up to date.</Notice> : <>
        {action !== 'History' && <blockquote className="max-h-36 overflow-auto border-l-2 border-accent pl-3 text-control text-secondary">
          <RenderText ticker={ticker} text={text} />
        </blockquote>}
        {editing ? <>
          {panel && <Notice>Choose the paragraphs around a chart to edit them separately.</Notice>}
          {!panel && <>
            <div className="flex flex-wrap gap-2">
              {['Summarise', 'Elaborate', 'Simplify'].map((name) =>
                <Button key={name} variant="accent" onClick={() => setAction(name)}>{name}</Button>)}
            </div>
            <div className="flex flex-wrap gap-1">
              {direct('Collapse into takeaway', BookOpen, 'Takeaway')}
              {direct('Fold into…', Combine, 'Fold into')}
              {direct('Remove repetition')}
              {direct('Give an example')}
              {conversation && direct('Promote to research', NotebookPen)}
              {conversation && quote && <Button variant="plain" icon={MessageCircle} onClick={() => {
                close()
                quote({ questionId: Number(question), text })
              }}>Ask about passage</Button>}
              {desk && !conversation && <Button variant="plain" icon={MessageCircle} onClick={(event) => {
                const from = event.currentTarget
                close()
                desk.ask(copy.key.startsWith('projection:') ? 'projection' : 'company',
                  { from, passage: true, subject: { title: copy.title, context: text } })
              }}>Ask</Button>}
            </div>
            <Disclosure title="Restructure">
              <div className="flex flex-wrap gap-1">{direct('Bullets', List)}{direct('Table', Table2)}{direct('Short paragraphs')}</div>
            </Disclosure>
            <div className="border-t border-rule pt-3">
              <h3 className="text-caption font-semibold text-secondary">Save in {ticker}</h3>
              <div className="flex flex-wrap gap-1">{marks.map((name, index) => direct(name, [Bookmark, StickyNote, Flag, CheckCheck, CircleHelp, BookMarked][index]))}</div>
            </div>
          </>}
          <div className="flex flex-wrap gap-1 border-t border-rule pt-2">
            {questionLevel && <>
              {group.length > 1 && direct('Consolidate conversation', Combine)}
              {direct('Rename question')}
              <Button variant="plain" onClick={() => commit([original('archive:' + question, copy.title, 'Archived')], 'Archive')}>Archive</Button>
            </>}
            {direct('History', History)}
          </div>
        </> : action === 'History' ? <>
          <h3 className="font-semibold">Original</h3>
          <RenderText ticker={ticker} text={base.original} />
          <Button onClick={() => commit([base], 'Restore original')}>Restore original</Button>
          {versions.map(({ entry, label }) => <Disclosure key={label} title={label}>
            <p className="whitespace-pre-wrap">{entry.text || 'Folded into another passage'}</p>
            {entry.original === base.original && <Button onClick={() => commit([entry], 'Restore revision')}>Restore revision</Button>}
          </Disclosure>)}
        </> : action === 'Expand permanently' ?
          <Button onClick={() => commit([replace(passage, text)])}>Keep expanded</Button>
          : manual ? <>
            {action !== 'Key insight' && <Field type="textarea" rows={3} label={action + (needsText ? '' : ' · Optional note')} value={note} onChange={(event) => setNote(event.target.value)} />}
            <Button variant="primary" unavailable={needsText && !note.trim()} onClick={() => accept(note.trim() || text)}>Save</Button>
          </> : merging && !target ? <Targets {...{ ticker, copies, promote }} from={passage} choose={setTarget} /> : <>
            {target && <div className="grid gap-1 rounded-control bg-tint p-3">
              <strong>{target.copy.title}</strong>
              <p className="line-clamp-4 text-control">{excerpt(target)}</p>
              <p className="text-caption">{promote ? 'Integrate into your personal research copy. Keep the answer.' : 'Combine the passages and fold the source.'}</p>
            </div>}
            {consolidate && <p>Combine {group.length} answers under the first question. Original exchanges stay in history.</p>}
            {(consolidate || target) && <Notice tone="warn">Check both sides for conflicting claims, periods and estimates. Discard the revision if it resolves a disagreement without evidence.</Notice>}
            {panel ? <Notice tone="warn">Select text without charts to continue.</Notice> : <>
              {manualTakeaway && <>
                <Field label="Write your own takeaway" value={note} onChange={(event) => setNote(event.target.value)} />
                <Button unavailable={!note.trim()} onClick={() => accept(note.trim())}>Collapse without an agent</Button>
              </>}
              {pending && <p role="status">Preparing your revision…</p>}
              {run.data && !pending && result === undefined && <Notice tone="loss">{run.data.error || run.data.status_label}</Notice>}
              {warning && <Notice tone="loss">{warning}</Notice>}
              {result && !warning && <>
                <h3 className="font-semibold text-accent">Proposed revision</h3>
                <RenderText ticker={ticker} text={result} section={copy.key.startsWith('section:') || promote} />
                <Notice>Check the meaning, qualifications and sources before accepting. Your original stays available.</Notice>
                {compare && <p className="whitespace-pre-wrap">{evidence}</p>}
              </>}
              <div className="flex flex-wrap gap-2">
                {result && !warning && <>
                  <Button variant="primary" onClick={() => accept(result)}>Accept</Button>
                  <Button onClick={() => setCompare(!compare)}>{compare ? 'Hide comparison' : 'Compare'}</Button>
                </>}
                <Button icon={Sparkles} pending={pending} onClick={generate}>{startRun.data ? 'Try again' : manualTakeaway ? 'Suggest a takeaway' : 'Preview revision'}</Button>
                <Button variant="plain" onClick={close}>{pending ? 'Close · Run continues' : 'Discard'}</Button>
              </div>
            </>}
          </>}
      </>}
    </div>
  </Dialog>
}
