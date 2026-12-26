import { useState } from 'react'

import { useArrangeLayout, type Level, type Panel } from '../../api/panels.ts'

type Change = { level: Level; saved?: boolean; error?: string }

/** Keep the optimistic level above the rows. Changing a level can unmount the panel that requested it. */
export function usePanelLevels(ticker: string, panels: Panel[]) {
  const arrange = useArrangeLayout(ticker)
  const [changes, setChanges] = useState<Record<number, Change>>({})
  const confirmed = panels.filter(({ id, level }) => changes[id]?.saved && changes[id].level === level)
  if (confirmed.length) {
    const pending = { ...changes }
    for (const { id } of confirmed) delete pending[id]
    setChanges(pending)
  }

  function choose(id: number, level: Level) {
    const mine = { level }
    setChanges((current) => ({ ...current, [id]: mine }))
    const finish = (result: Change) =>
      setChanges((current) => (current[id] === mine ? { ...current, [id]: result } : current))
    arrange.mutateAsync({ panels: [{ panel_id: id, level }] }).then(
      () => finish({ level, saved: true }),
      (failure: Error) => finish({ level, error: 'The level was not saved: ' + failure.message }),
    )
  }

  const shown = panels.map((panel) => {
    const change = changes[panel.id]
    return change && !change.error ? { ...panel, level: change.level } : panel
  })
  return { shown, choose, changes }
}
