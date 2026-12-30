import {
  skipToken,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { apiUrl } from './basePath.ts'
import { ApiError, request } from './client.ts'
import type { components } from './schema'
import { threadKey } from './thread.ts'

type Schemas = components['schemas']
type RunList = Schemas['RunList']

export type Run = Schemas['Run']
export type RunEvent = Schemas['RunEvent']

/** Kinds that are lines of a step's log. */
const LOG_KINDS = ['text', 'tool_call', 'tool_result']

/** Kinds after which the run's status, steps or totals differ, so the run is read again. */
const CHANGE_KINDS = [
  'run_started',
  'run_continued',
  'run_finished',
  'step_started',
  'step_finished',
  'findings',
  'usage',
]

/** Every kind the service names an event by. The stream drops a kind missing here, so a new one is added. */
export const EVENT_KINDS = [...LOG_KINDS, ...CHANGE_KINDS]

const POLL_MS = 5000
/** The runs one page of the list holds. */
export const RUNS_PAGE = 20
const MOST_ACTIVE = 100
const WRITE_MS = 200
const RECONNECT_MS = 3000
const NO_EVENTS: RunEvent[] = []

const RUNS = ['runs']
export const runKey = (runId: number | undefined) => ['run', runId]
const eventsKey = (runId: number) => ['run-events', runId]

export const isCompanyReply = (run: Run) =>
  run.kind === 'single_agent' && (run.request.agent === 'company-assistant' || run.request.agent === 'projection-assistant')

export const isActive = (run: Run) => run.status === 'queued' || run.status === 'running'

export const runsRefetchInterval = (runs: Run[] | undefined) => (runs?.some(isActive) ? POLL_MS : false)

export function useRun(runId: number | undefined) {
  return useQuery({
    queryKey: runKey(runId),
    queryFn: () => request<Run>('GET', `/runs/${runId}`),
    enabled: runId !== undefined,
  })
}

const lastSeq = (events: RunEvent[]) => events.at(-1)?.seq ?? 0

function withArrived(held: RunEvent[], arrived: RunEvent[]) {
  const events = [...held]
  for (const event of arrived) if (event.seq > lastSeq(events)) events.push(event)
  return events
}

/** Follows one run's stream into the query cache, from the last event held there. Returns what stops it. */
function followRun(client: QueryClient, runId: number, setConnected: (connected: boolean) => void) {
  let source: EventSource
  let arrived: RunEvent[] = []
  let writing: ReturnType<typeof setTimeout> | undefined
  let reconnecting: ReturnType<typeof setTimeout> | undefined

  const write = ({ ended = false } = {}) => {
    clearTimeout(writing)
    writing = undefined
    const events = arrived
    arrived = []
    if (events.length > 0) {
      client.setQueryData<RunEvent[]>(eventsKey(runId), (held = NO_EVENTS) => withArrived(held, events))
    }
    if (ended || events.some((event) => CHANGE_KINDS.includes(event.kind))) {
      client.invalidateQueries({ queryKey: runKey(runId) })
    }
  }

  const receive = (message: MessageEvent<string>) => {
    arrived.push(JSON.parse(message.data))
    // A long run replays thousands of events at once: they are written together.
    writing ??= setTimeout(() => write(), WRITE_MS)
  }

  const connect = () => {
    const after = lastSeq(client.getQueryData<RunEvent[]>(eventsKey(runId)) ?? NO_EVENTS)
    const opened = new EventSource(apiUrl(`/runs/${runId}/events/stream?after=${after}`))
    source = opened
    for (const kind of EVENT_KINDS) opened.addEventListener(kind, receive)
    opened.addEventListener('open', () => setConnected(true))
    opened.addEventListener('end', () => {
      opened.close()
      setConnected(false)
      write({ ended: true })
    })
    opened.addEventListener('error', () => {
      setConnected(false)
      // The browser connects again by itself unless the service answered with an error.
      if (opened.readyState !== EventSource.CLOSED) return
      write()
      reconnecting = setTimeout(connect, RECONNECT_MS)
    })
  }

  connect()
  return () => {
    clearTimeout(reconnecting)
    source.close()
    setConnected(false)
    write()
  }
}

/** A run's events, each once and in order. They stay in the cache, so a remount or a reconnect goes on from them. */
export function useRunEvents(runId: number): { events: RunEvent[]; connected: boolean } {
  const client = useQueryClient()
  const [connected, setConnected] = useState(false)
  const { data: run } = useRun(runId)
  const { data: events = NO_EVENTS } = useQuery<RunEvent[]>({
    queryKey: eventsKey(runId),
    queryFn: skipToken,
    staleTime: Infinity,
    gcTime: Infinity,
    structuralSharing: false,
  })
  // The stream of an ended run closes, so a run that is continued needs a new one.
  const phase = run && (isActive(run) ? 'active' : 'ended')

  useEffect(() => (phase ? followRun(client, runId, setConnected) : undefined), [client, runId, phase])

  return { events, connected }
}

const listed = (pages: RunList[]) => pages.flatMap((page) => page.runs)

/** The list's pages as one, without the runs that a newer run pushed onto a second page. */
const withoutRepeats = (pages: RunList[]) => [...new Map(listed(pages).map((run) => [run.id, run])).values()]

export function useRuns() {
  return useInfiniteQuery({
    queryKey: [...RUNS, 'list'],
    queryFn: ({ pageParam }) => request<RunList>('GET', `/runs?limit=${RUNS_PAGE}&offset=${pageParam}`),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => (last.more > 0 ? listed(pages).length : undefined),
    select: ({ pages }) => withoutRepeats(pages),
    refetchInterval: (query) => runsRefetchInterval(query.state.data && listed(query.state.data.pages)),
  })
}

/** The waiting and working runs, of every company or of one, from one read that all callers share. */
export function useActiveRuns(ticker?: string) {
  return useQuery({
    queryKey: [...RUNS, 'active'],
    queryFn: () => request<RunList>('GET', `/runs?active=true&limit=${MOST_ACTIVE}`),
    select: ({ runs }) => runs.filter((run) => ticker === undefined || run.company === ticker),
    refetchInterval: POLL_MS,
  })
}

export function useLastRun(ticker: string, kind: string) {
  return useQuery({
    queryKey: [...RUNS, 'last', ticker, kind],
    queryFn: () => {
      const filter = new URLSearchParams({ company: ticker, kind, limit: '1' })
      return request<RunList>('GET', `/runs?${filter}`)
    },
    select: ({ runs }): Run | null => runs[0] ?? null,
  })
}

export function useRunKinds() {
  return useQuery({
    queryKey: ['run-kinds'],
    queryFn: () => request<Schemas['RunKindList']>('GET', '/run-kinds'),
  })
}

async function keepAnswer(client: QueryClient, run: Run) {
  // A read that began before the request would bring the state before it back.
  await client.cancelQueries({ queryKey: runKey(run.id) })
  client.setQueryData(runKey(run.id), run)
  client.invalidateQueries({ queryKey: RUNS })
  client.invalidateQueries({ queryKey: ['company', run.company] })
  if (isCompanyReply(run)) client.invalidateQueries({ queryKey: threadKey(run.company) })
}

export function useStartRun() {
  const client = useQueryClient()
  return useMutation<Run, ApiError, { kind: string; company: string; request: object; budget_usd?: number }>({
    mutationFn: (start) => request<Run>('POST', '/runs', start),
    onSuccess: (run) => keepAnswer(client, run),
  })
}

export function useCancelRun() {
  const client = useQueryClient()
  return useMutation<Run, ApiError, number>({
    mutationFn: (runId) => request<Run>('POST', `/runs/${runId}/cancel`),
    onSuccess: (run) => keepAnswer(client, run),
  })
}

/** Takes up an ended run where it stopped; `budget_usd` is a further amount, which a run at its budget needs. */
export function useContinueRun() {
  const client = useQueryClient()
  return useMutation<Run, ApiError, { runId: number; budget_usd?: number }>({
    mutationFn: ({ runId, budget_usd }) => request<Run>('POST', `/runs/${runId}/continue`, { budget_usd }),
    onSuccess: (run) => keepAnswer(client, run),
  })
}
