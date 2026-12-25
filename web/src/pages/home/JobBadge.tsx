import type { Job } from '../../api/companies.ts'
import { Badge } from '../../ui/Badge.tsx'

export function JobBadge({ job }: { job: Job }) {
  const running = job.status === 'running'

  return (
    <Badge tone="info" symbol={running ? '▶' : '◷'}>
      {running ? 'Running' : 'Waiting'}
    </Badge>
  )
}
