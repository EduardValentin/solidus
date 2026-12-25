import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import { useAddPeer, useCompanySearch, useJob, usePeers, useRemovePeer } from '../../api/companies.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { Button } from '../../ui/Button.tsx'
import { JobBadge } from '../../ui/JobBadge.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { TextField } from '../../ui/TextField.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'

const TYPING_PAUSE_MS = 300

export function PeersEditor({ ticker }: { ticker: string }) {
  const peers = usePeers(ticker)
  const addPeer = useAddPeer(ticker)
  const removePeer = useRemovePeer(ticker)
  const [text, setText] = useState('')
  const query = useDebounced(text.trim(), TYPING_PAUSE_MS)
  const search = useCompanySearch(query)
  const [loads, setLoads] = useState<Record<string, number>>({})
  const field = useRef<HTMLDivElement>(null)

  const linked = peers.data ?? []
  const matches = text.trim() ? (search.data ?? []) : []
  const offered = matches.filter((match) => match.ticker !== ticker && !linked.includes(match.ticker))
  const failure = addPeer.error ?? removePeer.error

  // The pressed button leaves the page with its row, so the focus goes to the search field.
  const focusSearch = () => field.current?.querySelector('input')?.focus()

  function add(peer: string) {
    focusSearch()
    setText('')
    addPeer.mutateAsync(peer).then(
      ({ job }) => job && setLoads((current) => ({ ...current, [peer]: job.id })),
      () => {},
    )
  }

  function remove(peer: string) {
    focusSearch()
    removePeer.mutate(peer)
  }

  return (
    <section aria-labelledby="edit-peers" className={boxStyle}>
      <h3 id="edit-peers" className="m-0">
        Edit peers
      </h3>
      {peers.isError && (
        <Notice role="alert" tone="concern">
          The peers could not be read: {peers.error.message} <Button onClick={() => peers.refetch()}>Try again</Button>
        </Notice>
      )}
      {peers.data?.length === 0 && <Notice>No peer yet.</Notice>}
      <ul>
        {linked.map((peer) => (
          <li key={peer} className="flex flex-wrap items-center justify-between gap-10 border-t border-border py-10">
            <span>{peer}</span>
            {loads[peer] !== undefined && <PeerLoad ticker={ticker} jobId={loads[peer]} />}
            <Button onClick={() => remove(peer)}>
              Remove <VisuallyHidden>{peer}</VisuallyHidden>
            </Button>
          </li>
        ))}
      </ul>
      <div ref={field}>
        <TextField
          label="Find a peer"
          hideLabel
          type="search"
          placeholder="Find a peer"
          className="w-search max-tablet:w-full"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </div>
      {search.isLoading && (
        <Notice>
          <Spinner label="Searching" />
        </Notice>
      )}
      {search.isError && (
        <Notice role="alert" tone="concern">
          The search failed: {search.error.message}
        </Notice>
      )}
      {search.data?.length === 0 && <Notice role="status">No company at the SEC matches “{query}”.</Notice>}
      <ul>
        {offered.map((match) => (
          <li key={match.ticker} className="flex flex-wrap items-center justify-between gap-10 border-t border-border py-10">
            <span>
              {match.name} · {match.ticker}
            </span>
            <Button onClick={() => add(match.ticker)}>
              Add peer <VisuallyHidden>{match.name}</VisuallyHidden>
            </Button>
          </li>
        ))}
      </ul>
      {failure && (
        <Notice role="alert" tone="concern">
          {failure.message}
        </Notice>
      )}
    </section>
  )
}

/** The load of a peer just added; when it ends the panels and the explanations are read again. */
function PeerLoad({ ticker, jobId }: { ticker: string; jobId: number }) {
  const { data: job } = useJob(jobId)
  const client = useQueryClient()
  const ended = job?.status === 'done' || job?.status === 'failed'

  useEffect(() => {
    if (!ended) return
    client.invalidateQueries({ queryKey: ['panel-data', ticker] })
    client.invalidateQueries({ queryKey: ['explain', ticker] })
  }, [ended, ticker, client])

  if (!job || job.status === 'done') return null
  return (
    <span aria-live="polite" className="flex flex-wrap items-center gap-6 text-size-note text-muted">
      {job.status === 'failed' ? (
        <span className="text-concern">The load failed: {job.error}</span>
      ) : (
        <>
          <JobBadge job={job} />
          {job.progress}
        </>
      )}
    </span>
  )
}
