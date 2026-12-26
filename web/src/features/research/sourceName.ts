import type { ResearchItem } from '../../api/research.ts'
import { calendarDay } from '../../ui/format.ts'

type Source = ResearchItem['sources'][number]

const PERIODS: Record<string, string> = { Q: ', quarterly', TTM: ', last twelve months' }

const DATED: [RegExp, string][] = [
  [/^press-release-(\d{4}-\d{2}-\d{2})/, 'Press release'],
  [/^executive-change-(\d{4}-\d{2}-\d{2})/, 'Executive change filing'],
  [/^proxy-statement-(\d{4}-\d{2}-\d{2})/, 'Proxy statement'],
]

const words = (name: string) => name.replace(/[_-]/g, ' ')

const sentence = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)

function figureName(ref: string, labels: ReadonlyMap<string, string>) {
  const [, name = ref, period = ''] = ref.split(':')
  const label = labels.get(ref) ?? sentence(words(name.split('/').at(-1)!))
  return `${label}${PERIODS[period] ?? ''}`
}

function documentName(ref: string) {
  const path = ref.replace(/\.(md|json)$/, '').split('/').slice(1)
  const [first = ref, second] = path
  const annual = /^annual-report-(\d{4})$/.exec(first)
  if (annual && second) return `Annual report ${annual[1]}, ${words(second)}`
  if (first === 'web' && second) return `Web page, ${words(second)}`
  for (const [pattern, kind] of DATED) {
    const found = pattern.exec(first)
    if (found) return `${kind}, ${calendarDay(found[1]!)}`
  }
  return sentence(words(path.join(', ')))
}

/** A judgment's source in words, a figure under the label the company's page gives it. */
export function sourceName({ kind, ref }: Source, labels: ReadonlyMap<string, string>): string {
  if (kind === 'figure') return figureName(ref, labels)
  if (kind === 'document') return documentName(ref)
  return sentence(words(ref))
}
