import { useState, type MouseEvent } from 'react'

import type { Run, RunEvent } from '../../api/runs.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { stepName } from './stepName.ts'

type Line = { seq: number; words: string }

function words({ kind, payload }: RunEvent) {
  if (kind === 'text') return String(payload.text)
  if (kind === 'tool_call') return `Called ${payload.tool}`
  if (kind === 'tool_result' && payload.failed) return `${payload.tool} answered: ${payload.text}`
  return undefined
}

const logLines = (events: RunEvent[], stepKey: string) =>
  events.reduce<Line[]>((lines, event) => {
    const line = event.step === stepKey ? words(event) : undefined
    if (line !== undefined) lines.push({ seq: event.seq, words: line })
    return lines
  }, [])

/** What one step did. Open while the step works, until the owner opens or closes it. */
export function StepEvents({ step, events }: { step: Run['steps'][number]; events: RunEvent[] }) {
  const name = stepName(step)
  const [chosen, setChosen] = useState<boolean>()
  const lines = logLines(events, step.key)
  const working = step.status === 'running'
  const open = chosen ?? working

  if (lines.length === 0 && !working) return null

  const toggle = (click: MouseEvent) => {
    click.preventDefault()
    setChosen(!open)
  }

  return (
    <details open={open}>
      <summary className="py-12 text-size-note text-muted" onClick={toggle}>
        Events <VisuallyHidden>of {name}</VisuallyHidden>
      </summary>
      <div role="log" aria-label={`Events of ${name}`}>
        <ul className="text-size-note">
          {lines.map((line) => (
            <li key={line.seq} className="py-4 whitespace-pre-line">
              {line.words}
            </li>
          ))}
        </ul>
      </div>
    </details>
  )
}
