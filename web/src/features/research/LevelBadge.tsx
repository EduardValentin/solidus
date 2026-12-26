import type { ReactNode } from 'react'

import type { ResearchItem } from '../../api/research.ts'
import { Badge } from '../../ui/Badge.tsx'

export type JudgmentLevel = NonNullable<ResearchItem['level']>

export const LEVEL_WORDS: Record<JudgmentLevel, string> = { fine: 'Fine', watch: 'Watch', concern: 'Concern' }

const CUES: Record<JudgmentLevel, ReactNode> = {
  fine: <span data-cue="check">✓</span>,
  watch: <Outlined cue="triangle" shape="M9 2 17 16H1Z" mark="M9 7v4M9 13v1" />,
  concern: <Outlined cue="diamond" shape="M9 1l8 8-8 8-8-8Z" mark="M9 5v5M9 12v1" />,
}

export function LevelBadge({ level }: { level: JudgmentLevel }) {
  return (
    <Badge tone={level} symbol={CUES[level]}>
      {LEVEL_WORDS[level]}
    </Badge>
  )
}

/** A shape with an exclamation mark in it, which no character of the font has. */
function Outlined({ cue, shape, mark }: { cue: string; shape: string; mark: string }) {
  return (
    <svg data-cue={cue} viewBox="0 0 18 18" className="block size-icon fill-none stroke-current-color [stroke-width:1.5]">
      <path d={`${shape}${mark}`} />
    </svg>
  )
}
