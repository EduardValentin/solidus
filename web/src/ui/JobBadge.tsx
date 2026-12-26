import { Status } from './Status.tsx'

export function JobBadge({ job }: { job: { status: string } }) {
  return <Status status={job.status === 'running' ? 'running' : 'waiting'} />
}
