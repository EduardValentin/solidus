import { useState, type FormEvent } from 'react'

import type { Level } from '../../api/panels.ts'
import { DetailSlider } from '../../panels/frame/DetailSlider.tsx'
import { boxStyle } from '../../ui/boxStyle.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { TextField } from '../../ui/TextField.tsx'
import type { DraftPanel } from './useArrangementDraft.ts'

type Props = {
  panel: DraftPanel
  /** What deleting the panel does. Without it the panel is hidden instead. */
  removal?: string
  onRename: (title: string) => void
  onLevel: (level: Level) => void
  onHide: () => void
  onDelete: () => void
}

/** The selected panel's title, level of detail, and the way off the page. Give it the panel's id as its key. */
export function PanelEditor({ panel, removal, onRename, onLevel, onHide, onDelete }: Props) {
  const [text, setText] = useState(panel.title)
  const [asking, setAsking] = useState(false)

  function rename(event: FormEvent) {
    event.preventDefault()
    const title = text.trim()
    setText(title || panel.title)
    if (title && title !== panel.title) onRename(title)
  }

  return (
    <section aria-labelledby="picked" className={`mt-20 ${boxStyle}`}>
      <h2 id="picked" className="mt-0 mb-14">
        Picked up · {panel.title}
      </h2>
      <div className="flex flex-wrap items-center gap-9">
        <form className="flex flex-wrap items-center gap-9" onSubmit={rename}>
          <TextField label="Title" value={text} onChange={(event) => setText(event.target.value)} />
          <Button type="submit">Rename</Button>
        </form>
        {removal ? (
          <Button onClick={() => setAsking(true)}>Delete</Button>
        ) : (
          <Button onClick={onHide}>Hide</Button>
        )}
      </div>
      <div className="mt-14 flex flex-wrap items-center justify-between gap-9">
        Detail
        <DetailSlider title={panel.title} level={panel.level} onLevel={onLevel} />
      </div>
      {removal && (
        <Dialog open={asking} title={`Delete ${panel.title}?`} onClose={() => setAsking(false)}>
          <p className="mb-14">{removal}</p>
          <Button className="mr-9" onClick={onDelete}>
            Delete the panel
          </Button>
        </Dialog>
      )}
    </section>
  )
}
