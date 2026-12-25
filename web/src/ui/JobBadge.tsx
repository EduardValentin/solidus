import { Badge } from './Badge.tsx'

export function JobBadge({ job }: { job: { status: string } }) {
  const running = job.status === 'running'

  return (
    <Badge tone="info" symbol={running ? '▶' : '◷'}>
      {running ? 'Running' : 'Waiting'}
    </Badge>
  )
}
