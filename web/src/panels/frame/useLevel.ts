import { useState } from 'react'

import type { Level } from '../../api/panels.ts'

/** The level a panel is drawn at: the one just chosen, until the stored one says the same or the save fails. */
export function useLevel(stored: Level, save: (level: Level) => Promise<unknown>) {
  const [choice, setChoice] = useState<{ level: Level; saved: boolean } | null>(null)
  const [error, setError] = useState<string | null>(null)

  if (choice?.saved && choice.level === stored) setChoice(null)
  const level = choice?.level ?? stored

  function choose(next: Level) {
    if (next === level) return
    const mine = { level: next, saved: false }
    setChoice(mine)
    setError(null)
    save(next).then(
      () => setChoice((current) => (current === mine ? { ...mine, saved: true } : current)),
      (failure: Error) => {
        setChoice((current) => (current === mine ? null : current))
        setError(`The level was not saved: ${failure.message}`)
      },
    )
  }

  return { level, choose, error }
}
