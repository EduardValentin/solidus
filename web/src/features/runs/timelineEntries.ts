import type { RunEvent } from '../../api/runs.ts'
import type { TimelineEntry } from '../../ui/Timeline.tsx'

const words = (name: string) => name.replace(/[_-]/g, ' ')

const sentence = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)

function argumentsOf(text: unknown): Record<string, unknown> {
  try {
    const read: unknown = JSON.parse(String(text))
    return read && typeof read === 'object' ? (read as Record<string, unknown>) : {}
  } catch {
    return {}
  }
}

/** The document a path names, such as `business` for `CELH/annual-report-2025/business.md`. */
const documentName = (path: string) => words(path.split('/').at(-1)!.replace(/\.\w+$/, ''))

/** What a tool call was made on. Only these named arguments are shown, never the call as it was sent. */
function targetOf(text: unknown): string | undefined {
  const args = argumentsOf(text)
  const named = (key: string) => (typeof args[key] === 'string' && args[key] !== '' ? (args[key] as string) : undefined)
  const statement = named('statement')
  const path = named('path')

  return (
    named('peer') ??
    (path && documentName(path)) ??
    named('query') ??
    (named('table') && words(named('table')!)) ??
    (statement && [words(statement), args.fiscal_year && `FY${args.fiscal_year}`].filter(Boolean).join(' ')) ??
    (named('line_item') && words(named('line_item')!)) ??
    named('name') ??
    named('ticker') ??
    named('company')
  )
}

function entry({ seq, at, kind, payload }: RunEvent): TimelineEntry | undefined {
  const shared = { key: seq, at }
  const tool = () => sentence(words(String(payload.tool)))
  if (kind === 'text') return { ...shared, action: String(payload.text) }
  if (kind === 'tool_call') return { ...shared, action: tool(), target: targetOf(payload.text) }
  if (kind === 'tool_result' && payload.failed) {
    return { ...shared, action: `${tool()} failed`, detail: String(payload.text), failed: true }
  }
  return undefined
}

/** The events of each step that are shown, in order. */
export function timelines(events: RunEvent[]): Map<string, TimelineEntry[]> {
  const steps = new Map<string, TimelineEntry[]>()
  for (const event of events) {
    const shown = event.step ? entry(event) : undefined
    if (!shown) continue
    const entries = steps.get(event.step!)
    if (entries) entries.push(shown)
    else steps.set(event.step!, [shown])
  }
  return steps
}
