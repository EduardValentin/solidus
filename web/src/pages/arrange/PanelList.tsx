import { useLayoutEffect, useRef } from 'react'

import { SortableList, SortableRow, type MoveControl } from '../../ui/SortableRow.tsx'
import type { DraftPanel } from './useArrangementDraft.ts'
import { useRowDrag } from './useRowDrag.ts'

type Props = {
  panels: DraftPanel[]
  selected: number | null
  /** Called for the handle and for a move; the row is only picked. */
  onSelect: (id: number) => void
  /** Called for the row's name. */
  onOpen: (id: number) => void
  onMove: (id: number, to: number) => void
  announce: (words: string) => void
}

/** The shown panels as rows, moved by dragging a handle, by its arrow keys or by the row's buttons. */
export function PanelList({ panels, selected, onSelect, onOpen, onMove, announce }: Props) {
  const movedWith = useRef<{ id: number; control: MoveControl } | null>(null)
  const { list, dragged, handleProps } = useRowDrag({
    onPickUp: onSelect,
    onDrop: (id, to) => move(id, to, 'handle'),
  })

  // Moving a row in the document can take the focus from it.
  useLayoutEffect(() => {
    if (!movedWith.current) return
    const { id, control } = movedWith.current
    movedWith.current = null
    const row = list.current!.children[panels.findIndex((panel) => panel.id === id)]
    const find = (name: MoveControl) => row?.querySelector<HTMLButtonElement>(`[data-control="${name}"]`)
    const used = find(control)
    const target = used?.disabled ? find('handle') : used
    target?.focus()
  }, [list, panels])

  function move(id: number, to: number, control: MoveControl) {
    const panel = panels.find((each) => each.id === id)
    if (!panel || !panels[to]) return
    movedWith.current = { id, control }
    onSelect(id)
    onMove(id, to)
    announce(`${panel.title}, position ${to + 1} of ${panels.length}`)
  }

  return (
    <SortableList ref={list}>
      {panels.map((panel, index) => (
        <SortableRow
          key={panel.id}
          title={panel.title}
          index={index}
          count={panels.length}
          selected={panel.id === selected}
          offset={dragged?.id === panel.id ? dragged.offset : null}
          destination={dragged !== null && dragged.id !== panel.id && dragged.to === index}
          handleProps={handleProps(panel.id)}
          onPick={() => onSelect(panel.id)}
          onOpen={() => onOpen(panel.id)}
          onMove={(to, control) => move(panel.id, to, control)}
        />
      ))}
    </SortableList>
  )
}
