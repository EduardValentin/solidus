import { NotebookText, TriangleAlert } from 'lucide-react'
import { createContext, useContext, useState } from 'react'

import type { Level, PanelData } from '../../api/panels.ts'
import { Button, IconButton } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Text } from '../../ui/Text.tsx'
import { DEFAULT_RANGE } from '../chart/chartRange.ts'
import { notDrawn } from '../chart/notDrawn.ts'
import type { Chart } from '../chart/useChart.ts'
import { gapNotes } from './gapNotes.ts'

export const OpenGaps = createContext<(() => void) | undefined>(undefined)

export function notesFor(data: PanelData, level: Level, chart?: Chart) {
  const gaps = gapNotes(data, level, chart?.range ?? DEFAULT_RANGE)
  const missing = data.series.filter((series) => series.missing !== null)
  const notes = [...(chart && level !== 'all_data' ? notDrawn(chart.shown) : []), ...(data.table?.notes ?? [])]
  return gaps.length || missing.length || notes.length
    ? { hasGaps: gaps.length > 0, missing, notes: [...new Set([...gaps, ...notes])] }
    : null
}

type Notes = NonNullable<ReturnType<typeof notesFor>>

export function NotesList({ notes }: { notes: Notes }) {
  return (
    <Text as="ul" kind="support">
      {notes.missing.map((each) => (
        <li key={each.key} className="mt-3 first:mt-0">
          <span className="font-medium">{each.label}</span>: <span>{each.missing}</span>
        </li>
      ))}
      {notes.notes.map((note) => (
        <li key={note} className="mt-3 first:mt-0">
          {note}
        </li>
      ))}
    </Text>
  )
}

export function AllGaps({ close }: { close: () => void }) {
  const open = useContext(OpenGaps)
  return (
    open && (
      <Button
        variant="plain"
        onClick={() => {
          close()
          open()
        }}
      >
        All gaps
      </Button>
    )
  )
}

export function PanelNotes({ title, notes, compact }: { title: string; notes: Notes; compact?: boolean }) {
  const [open, setOpen] = useState(false)
  const allGaps = useContext(OpenGaps)
  const close = () => setOpen(false)
  const label = notes.hasGaps ? 'Data gaps' : 'Notes'
  return (
    <>
      {compact ? (
        <IconButton
          label={label}
          icon={notes.hasGaps ? TriangleAlert : NotebookText}
          aria-haspopup="dialog"
          onClick={() => setOpen(true)}
        />
      ) : <Button
        size="compact"
        icon={notes.hasGaps ? TriangleAlert : NotebookText}
        variant="plain"
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        {label}
      </Button>}
      {open && (
        <Dialog
          open
          title={title + ' · ' + label}
          onClose={close}
          footer={notes.hasGaps && allGaps && <AllGaps close={close} />}
        >
          <NotesList notes={notes} />
        </Dialog>
      )}
    </>
  )
}

export function TableNotes({ data, level, chart }: { data: PanelData; level: Level; chart?: Chart }) {
  const notes = notesFor(data, level, chart)
  return (
    notes && (
      <div className="border-t border-rule px-2 py-2">
        <PanelNotes title={data.title} notes={notes} />
      </div>
    )
  )
}
