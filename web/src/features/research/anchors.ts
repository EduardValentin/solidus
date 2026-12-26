import type { ResearchItem } from '../../api/research.ts'

const written = (name: string) => name.replace(/[^\p{Letter}\p{Number}_]/gu, '-')

/** A judgment's target, as the service takes it: `judgment:panel:7` judges `panel:7`. */
export const targetOf = (item: ResearchItem['item']) => item.replace(/^judgment:/, '')

export const sectionAnchor = (key: string) => `section-${written(key)}`

export const judgmentAnchor = (item: ResearchItem['item']) => `judgment-${written(targetOf(item))}`
