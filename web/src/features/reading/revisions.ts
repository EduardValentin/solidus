import type { Copy, Edit } from '../../api/notebook.ts'
import type { QuestionGroup, QuestionScope } from '../../api/thread.ts'
import { judgmentAnchor, sectionAnchor } from '../research/anchors.ts'

export type Passage = { copy: Copy; start: number; end: number }
export const whole = (copy: Copy): Passage => ({ copy, start: 0, end: copy.text.length })
export const excerpt = ({ copy, start, end }: Passage) => copy.text.slice(start, end)
export const original = (key: string, title: string, text: string, source = ''): Copy =>
  ({ key, title, original: text, text, source, folds: [], detail: '' })

export function destination(ticker: string, key: string) {
  const root = '/companies/' + encodeURIComponent(ticker)
  const [, scope, id] = key.split(':')
  if (key.startsWith('answer:')) return root + '/questions' + (scope === 'projection' ? '?scope=projection' : '') + '#question-' + Number(id)
  if (key.startsWith('projection:')) return root + '/projection#reasoning'
  return root + '/research#' + (key.startsWith('judgment:') ? judgmentAnchor(key) : sectionAnchor(key.replace(/^section:/, '')))
}

export function answers(group: QuestionGroup, scope: QuestionScope) {
  return group.messages.flatMap(({ id, reply, text }) =>
    reply.text && ['done', 'budget_reached'].includes(reply.state)
      ? [original(['answer', scope, group.question_id, id].join(':'), text, reply.text)] : [])
}

export function latest(edits: Edit[]) {
  return new Map(edits.flatMap((edit) => edit.copies.map((copy) => [copy.key, copy] as const)))
}

export function current(book: Map<string, Copy>, base: Copy) {
  const copy = book.get(base.key)
  return copy?.original === base.original ? copy : base
}

export function paragraphs(copy: Copy) {
  return Array.from(copy.text.matchAll(/\S[\s\S]*?(?=\n[ \t]*\n|$)/g), (match) =>
    ({ copy, start: match.index, end: match.index + match[0].length }))
}

export function replace({ copy, start, end }: Passage, replacement: string): Copy {
  const delta = replacement.length - (end - start)
  const text = copy.text.slice(0, start) + replacement + copy.text.slice(end)
  const folds = copy.folds.flatMap((fold) => {
    if (fold.end <= start) return [fold]
    if (fold.start >= end) return [{ ...fold, start: fold.start + delta, end: fold.end + delta }]
    return []
  })
  return { ...copy, text, folds }
}

export function integrate(from: Passage, to: Passage, result: string, keep: boolean): Copy[] {
  if (from.copy.key !== to.copy.key) {
    const target = replace(to, result)
    return keep ? [target] : [target, replace(from, '')]
  }
  const [first, last] = from.start < to.start ? [from, to] : [to, from]
  if (first.end > last.start) throw new Error('Choose a different paragraph.')
  const copy = replace(last, last === to ? result : '')
  return [replace({ ...first, copy }, first === to ? result : '')]
}

export const complex = ['Elaborate', 'Give an example', 'Fold into', 'Promote to research', 'Consolidate conversation', 'Glossary']
export const marks = ['Key insight', 'Personal note', 'Revisit', 'Verify', 'Open question', 'Glossary']
export const hasPanel = (text: string) => /\[\[panel:/i.test(text)

export function protectedTokens(text: string) {
  const tokens = /\[[^\]\n]+\]|(?:FY|Q|USD\s*|EUR\s*|GBP\s*)?[-+−(]?[$€£¥]?\d+(?:[,.]\d+)*(?:%|[kmbtx]\b|\s*(?:million|billion|trillion|thousand|bps|shares|times|years|months|days|percentage points|percent)\b)?\)?|\b(?:January|February|March|April|May(?=\s+\d)|June|July|August|September|October|November|December)\b/gi
  return [...text.matchAll(tokens)]
}

export function refusal(action: string, evidence: string, result: string) {
  if (!result.trim() || /^REFUSE/i.test(result)) return result || 'No revision returned.'
  if (hasPanel(result) || /\]\(|<\/?[a-z]|^```/im.test(result)) return 'Unexpected formatting. Try again.'
  if (/\b(no|not|never|cannot|unlikely|without)\b/i.test(evidence) !== /\b(no|not|never|cannot|unlikely|without)\b/i.test(result))
    return 'The revision changes a negative qualification. Check the original.'
  const before = new Set(protectedTokens(evidence).map((token) => token[0]))
  const after = new Set(protectedTokens(result).map((token) => token[0]))
  const added = [...after].filter((fact) => !before.has(fact))
  const lost = ['Takeaway', 'Glossary'].includes(action) ? [] : [...before].filter((fact) => !after.has(fact))
  if (added.length || lost.length) return 'Figures, units or sources changed. Check ' + [...added, ...lost].join(', ')
  if (!complex.includes(action) && action !== 'Takeaway' && [...before].join(' ') !== [...after].join(' '))
    return 'The revision reordered figures or sources. Check their attribution.'
  if (action === 'Table' && !tableRows(result)) return 'The table could not be read. Try again.'
}

export function tableRows(text: string) {
  const rows = text.trim().split('\n').map((line) => line.trim().replace(/^\||\|$/g, '').split('|').map((cell) => cell.trim()))
  if (rows.length >= 3 && rows[0].length > 1 && rows.every((row) => row.length === rows[0].length)
    && rows[1].every((cell) => /^:?-{3,}:?$/.test(cell))) return [rows[0], ...rows.slice(2)]
}
