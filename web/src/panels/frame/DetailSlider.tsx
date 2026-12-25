import { useEffect, useRef } from 'react'

import type { Level } from '../../api/panels.ts'
import { LEVELS, levelIndex } from './levels.ts'

type Props = { title: string; level: Level; onLevel: (level: Level) => void }

export function DetailSlider({ title, level, onLevel }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const index = levelIndex(level)
  const { name, icon } = LEVELS[index]

  useEffect(() => {
    input.current!.value = String(index)
  }, [index])

  // React's onChange fires all through a drag; the browser's change event fires on release.
  useEffect(() => {
    const range = input.current!
    const commit = () => onLevel(LEVELS[Number(range.value)].level)
    range.addEventListener('change', commit)
    return () => range.removeEventListener('change', commit)
  }, [onLevel])

  return (
    <label className="ml-auto flex items-center gap-5">
      <span className="flex items-center gap-4">
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.9"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="w-14"
        >
          <path d={icon} />
        </svg>
        {name}
      </span>
      <input
        ref={input}
        type="range"
        min={0}
        max={LEVELS.length - 1}
        step={1}
        defaultValue={index}
        aria-label={`${title} detail`}
        aria-valuetext={name}
        onInput={(event) =>
          event.currentTarget.setAttribute('aria-valuetext', LEVELS[Number(event.currentTarget.value)].name)
        }
        className="w-slider @max-[310px]:w-64"
      />
    </label>
  )
}
