import type { Job } from '../../api/companies.ts'
import { Status } from '../../ui/Status.tsx'

/** Whether the company's jobs wait or work. `firstLoad` words the work of a company that holds nothing yet. */
export function JobStatus({ jobs, firstLoad }: { jobs: Pick<Job, 'status'>[]; firstLoad?: boolean }) {
  const working = jobs.some((job) => job.status === 'running')

  return <Status status={working ? (firstLoad ? 'loading' : 'running') : 'waiting'} />
}
