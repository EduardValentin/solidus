import type { JudgmentItem, ResearchItem } from '../../api/research.ts'
import { targetOf } from './anchors.ts'

/** The nine judgments every research run writes are those of a statement. */
export const standardJudgments = (items: ResearchItem[]) =>
  items.filter((item): item is JudgmentItem => item.kind === 'judgment' && targetOf(item.item).startsWith('statement:'))
