import { AlignLeft, Archive, BookMarked, BookOpen, Bookmark, CheckCheck, ChevronRight, CircleHelp, Combine, Flag, History, Lightbulb, List, MessageCircle, Minimize2, NotebookPen, PenLine, RemoveFormatting, Scissors, StickyNote, Table2, TextQuote, UnfoldVertical, type LucideIcon } from 'lucide-react'
import { useState } from 'react'

import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { Button } from '../../ui/Button.tsx'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'

const categories = ['Rewrite', 'Structure', 'Save'] as const
type Category = typeof categories[number]

export function PassageTools({ choose, ask, answer, question, several, archive, panel, fold }: {
  choose: (action: string) => void
  ask?: () => void
  answer: boolean
  question: boolean
  several: boolean
  archive: () => void
  panel: boolean
  fold: () => void
}) {
  const [category, select] = useState<Category>('Rewrite')
  const row = (label: string, Icon: LucideIcon, press = () => choose(label)) =>
    <ListRow density="compact" onChoose={press} title={<span className="flex items-center gap-3">
      <span className="grid size-8 place-items-center rounded-control bg-tint text-accent"><Icon size={17} aria-hidden /></span>
      {label}
      <ChevronRight className="ml-auto text-quiet" size={16} aria-hidden />
    </span>} />
  return <>
    {!panel && <>
      <SegmentedControl equal label="Passage tools" options={categories.map(value => ({ value, label: value }))} value={category} onChange={select} />
      <RecordList frame="plain">
        {category === 'Rewrite' && <>
          {row('Summarise', Minimize2)}
          {row('Simplify', RemoveFormatting)}
          {row('Elaborate', UnfoldVertical)}
          {row('Give an example', Lightbulb)}
          {row('Remove repetition', Scissors)}
        </>}
        {category === 'Structure' && <>
          {row('Collapse into takeaway', BookOpen, () => choose('Takeaway'))}
          {row('Short paragraphs', AlignLeft)}
          {row('Bullets', List)}
          {row('Table', Table2)}
          {question && several && row('Consolidate conversation', TextQuote)}
        </>}
        {category === 'Save' && <>
          {row('Key insight', Bookmark)}
          {row('Personal note', StickyNote)}
          {row('Revisit', Flag)}
          {row('Verify', CheckCheck)}
          {row('Open question', CircleHelp)}
          {row('Glossary', BookMarked)}
          {answer && row('Promote to research', NotebookPen)}
        </>}
      </RecordList>
    </>}
    <div className="grid grid-cols-2 gap-2 border-t border-rule pt-3">
      {!panel && <Button variant="accent" icon={Combine} onClick={fold}>Fold into…</Button>}
      {!panel && ask && <Button icon={MessageCircle} onClick={ask}>Ask</Button>}
      <Button className={question || !ask ? undefined : 'col-span-2'} variant="plain" icon={History} onClick={() => choose('History')}>History</Button>
      {question && <Button variant="plain" icon={PenLine} onClick={() => choose('Rename question')}>Rename question</Button>}
      {question && <Button variant="plain" icon={Archive} onClick={archive}>Archive</Button>}
    </div>
  </>
}
