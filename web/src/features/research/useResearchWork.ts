import { useActiveRuns } from '../../api/runs.ts'

const RESEARCH_KINDS = ['research', 'judgment']

/** Whether a research or judgment run of the company waits or works; asking is unavailable then, and until it is known. */
export function useResearchWork(ticker: string) {
  const { data: active } = useActiveRuns(ticker)
  const working = active?.some((run) => RESEARCH_KINDS.includes(run.kind)) ?? false
  return { unavailable: working ? 'Run in progress' : active === undefined }
}
