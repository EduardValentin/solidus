import type { ResearchItem } from '../../api/research.ts'

export type JudgmentLevel = NonNullable<ResearchItem['level']>

export const LEVEL_WORDS: Record<JudgmentLevel, string> = { fine: 'Fine', watch: 'Watch', concern: 'Concern' }
