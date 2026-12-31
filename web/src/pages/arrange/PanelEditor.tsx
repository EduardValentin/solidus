import { EyeOff, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import type { Layout, Level, Tab } from '../../api/panels.ts'
import { hasPlot } from '../../panels/registry.ts'
import { LEVELS, readingLevel } from '../../panels/frame/levels.ts'
import { Button } from '../../ui/Button.tsx'
import { ConfirmDialog } from '../../ui/ConfirmDialog.tsx'
import { Field, Select } from '../../ui/Field.tsx'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { TabOptions } from './TabOptions.tsx'
import type { DraftPanel } from './useArrangementDraft.ts'

type Props = {
  panel: DraftPanel
  tabs: Layout['tabs']
  /** What deleting the panel does. Without it the panel is hidden instead. */
  removal?: string
  onRename: (title: string) => void
  onLevel: (level: Level) => void
  onTab: (tab: Tab) => void
  onHide: () => void
  onDelete: () => void
}

/** The selected panel's title, level of detail, subject, and the way off the page. Give it the panel's id as its key. */
export function PanelEditor({ panel, tabs, removal, onRename, onLevel, onTab, onHide, onDelete }: Props) {
  const options = LEVELS.filter(({ level }) =>
    panel.type === 'figure' ? level !== 'all_data' : panel.type && !hasPlot(panel.type) && level !== 'glance',
  ).map(({ level, name }) => ({ value: level, label: name }))
  const [text, setText] = useState(panel.title)
  const [asking, setAsking] = useState(false)

  function rename(event: FormEvent) {
    event.preventDefault()
    const title = text.trim()
    setText(title || panel.title)
    if (title && title !== panel.title) onRename(title)
  }

  return (
    <div className="grid gap-4">
      <form className="flex items-end gap-2" onSubmit={rename}>
        <Field label="Title" className="flex-1" value={text} onChange={(event) => setText(event.target.value)} />
        <Button type="submit">Rename</Button>
      </form>
      {panel.type && options.length > 1 && (
        <SegmentedControl
          label="Detail"
          showLabel
          equal
          options={options}
          value={readingLevel({ type: panel.type, level: panel.level })}
          onChange={onLevel}
        />
      )}
      <Select label="Move to subject" value={panel.tab} onChange={(event) => onTab(event.target.value as Tab)}>
        <TabOptions tabs={tabs} />
      </Select>
      <div>
        {removal ? (
          <Button variant="destructive" icon={Trash2} onClick={() => setAsking(true)}>
            Delete
          </Button>
        ) : (
          <Button icon={EyeOff} onClick={onHide}>
            Hide
          </Button>
        )}
      </div>
      {removal && (
        <ConfirmDialog
          open={asking}
          title={`Delete ${panel.title}?`}
          action="Delete the panel"
          destructive
          onClose={() => setAsking(false)}
          onConfirm={onDelete}
        >
          <p>{removal}</p>
        </ConfirmDialog>
      )}
    </div>
  )
}
