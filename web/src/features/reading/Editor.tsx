import { ArrowLeft, Sparkles } from 'lucide-react'
import { useContext, useState, type ContextType } from 'react'

import type { Copy } from '../../api/notebook.ts'
import { PassageTools } from './PassageTools.tsx'
import { changes } from './useRevision.ts'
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
import { current, excerpt, hasPanel, marks, original, replace, type Passage } from './revisions.ts'
import { Targets } from './Targets.tsx'

type Props = {
  owner: string
  book: NonNullable<ContextType<typeof Book>>
  base: Copy
  conversation?: Copy[]
  passage: Passage
  action: string
  revision: number
  close: () => void
}

export function Editor({ owner, book, base, conversation, passage, action: initial, revision, close }: Props) {
  const { ticker, copies, edits, save, read } = book
  const desk = useContext(Workspace)
  const quote = useContext(QuoteAnswer)
  const { copy, start, end } = passage
  const [snapshot] = useState(conversation)
  const [action, setAction] = useState(initial)
  const [target, setTarget] = useState<Passage>()
  const [note, setNote] = useState('')
  const text = excerpt(passage)
  const promote = action === 'Promote to research'
  const consolidate = action === 'Consolidate conversation'
  const group = conversation?.map((answer) => current(copies, answer)).filter((answer) => answer.text.trim()) ?? []
  const job = { owner, action, passage, revision, target, conversation, group: consolidate ? group : undefined }
  function begin(name = action) {
    book.editor.begin({ ...job, action: name })
    close()
  }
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
    commit(changes(job, value))
  }
  const editing = action === 'Edit'
  const questionLevel = conversation && whole
  const panel = hasPanel(text)
  const manualTakeaway = action === 'Takeaway'
  return <Dialog open title={editing ? title : action} onClose={close} pending={save.isPending}>
    <div key={action} className="grid min-w-0 gap-3 wrap-anywhere">
      {!editing && initial === 'Edit' && <Button className="justify-self-start" variant="plain" icon={ArrowLeft} onClick={() => {
        setAction('Edit')
        setTarget(undefined)
        setNote('')
      }}>All tools</Button>}
      <Refusal error={read.error ?? save.error} />
      {blocked ? <Notice tone="warn">Reopen the passage after your notebook and source are up to date.</Notice> : <>
        {editing ? <blockquote className="line-clamp-2 border-l-2 border-accent pl-3 text-control text-secondary">{text}</blockquote>
          : action !== 'History' && <blockquote className="max-h-36 overflow-auto border-l-2 border-accent pl-3 text-control text-secondary">
            <RenderText ticker={ticker} text={text} />
          </blockquote>}
        {editing ? <>
          {panel && <Notice>Choose the paragraphs around a chart to edit them separately.</Notice>}
          <PassageTools choose={setAction} answer={!!conversation} question={!!questionLevel} several={group.length > 1}
            panel={panel} fold={() => begin('Fold into')}
            archive={() => commit([original('archive:' + question, copy.title, 'Archived')], 'Archive')}
            ask={conversation ? quote ? () => {
              close()
              quote({ questionId: Number(question), text })
            } : undefined : desk ? () => {
              const from = document.activeElement as HTMLElement
              close()
              desk.ask(copy.key.startsWith('projection:') ? 'projection' : 'company',
                { from, passage: true, subject: { title: copy.title, context: text } })
            } : undefined} />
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
          </> : promote && !target ? <Targets {...{ ticker, copies }} choose={setTarget} /> : <>
            {target && <div className="grid gap-1 rounded-control bg-tint p-3">
              <strong>{target.copy.title}</strong>
              <p className="line-clamp-4 text-control">{excerpt(target)}</p>
              <p className="text-caption">Integrate into your personal research copy. Keep the answer.</p>
            </div>}
            {consolidate && <p>Combine {group.length} answers under the first question. Original exchanges stay in history.</p>}
            {(consolidate || target) && <Notice tone="warn">Check both sides for conflicting claims, periods and estimates. Discard the revision if it resolves a disagreement without evidence.</Notice>}
            {panel ? <Notice tone="warn">Select text without charts to continue.</Notice> : <>
              {manualTakeaway && <>
                <Field label="Write your own takeaway" value={note} onChange={(event) => setNote(event.target.value)} />
                <Button unavailable={!note.trim()} onClick={() => accept(note.trim())}>Collapse without an agent</Button>
              </>}
              <Button variant="primary" icon={Sparkles} onClick={() => begin()}>{manualTakeaway ? 'Suggest a takeaway' : 'Preview revision'}</Button>
            </>}
          </>}
      </>}
    </div>
  </Dialog>
}
