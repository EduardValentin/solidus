import { useRef, useState, type KeyboardEvent, type MouseEvent } from 'react'

import type { Level } from '../../api/panels.ts'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { LEVELS } from './levels.ts'

const options = LEVELS.map(({ name, level }) => ({ label: name, value: level }))

type Props = { label: string; level: Level; onChoose: (level: Level) => void }

/** The detail of a panel. Arrow keys move the choice and leave it open; Enter, Space or a click takes it. */
export function DetailChoice({ label, level, onChoose }: Props) {
  const [choice, setChoice] = useState(level)
  // A browser also clicks the radio an arrow key moves to.
  const arrowing = useRef(false)

  function take(target: EventTarget) {
    if (target instanceof HTMLInputElement) onChoose(target.value as Level)
  }

  function onKeyDown(event: KeyboardEvent) {
    arrowing.current = event.key.startsWith('Arrow')
    // A browser sends no click for Space on a checked radio, which the radio an arrow moved to is.
    if (event.key !== 'Enter' && event.key !== ' ') return
    event.preventDefault()
    take(event.target)
  }

  return (
    // eslint-disable-next-line jsx-a11y-x/no-static-element-interactions -- the radios inside are the controls
    <div
      onKeyDown={onKeyDown}
      onKeyUp={() => (arrowing.current = false)}
      onClick={({ target }: MouseEvent) => !arrowing.current && take(target)}
    >
      <SegmentedControl label={label} options={options} value={choice} equal onChange={setChoice} />
    </div>
  )
}
