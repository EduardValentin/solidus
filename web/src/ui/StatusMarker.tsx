import { Badge } from './Badge.tsx'

const STATUSES = {
  ahead: { tone: 'fine', cue: '↑', word: 'Ahead' },
  on_track: { tone: 'fine', cue: '✓', word: 'On track' },
  behind: { tone: 'concern', cue: '↓', word: 'Behind' },
  no_data: { tone: 'info', cue: '∅', word: 'No data' },
} as const

export type TrackingStatusName = keyof typeof STATUSES

export function StatusMarker({ status }: { status: TrackingStatusName }) {
  const { tone, cue, word } = STATUSES[status]
  return (
    <Badge tone={tone} symbol={cue}>
      {word}
    </Badge>
  )
}
