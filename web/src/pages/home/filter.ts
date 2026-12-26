import type { CompanyEntry } from '../../api/companies.ts'
import { DEPTH_WORDS } from './depth.ts'

export type Filter = { text: string; depth: keyof typeof DEPTH_WORDS | ''; attentionOnly: boolean }

export const NO_FILTER: Filter = { text: '', depth: '', attentionOnly: false }

export function matches(company: CompanyEntry, { text, depth, attentionOnly }: Filter): boolean {
  return (
    `${company.ticker} ${company.name}`.toLowerCase().includes(text.trim().toLowerCase()) &&
    (depth === '' || company.depth === depth) &&
    (!attentionOnly || company.attention.length > 0)
  )
}
