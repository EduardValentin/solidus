import { Text } from '../../ui/Text.tsx'
import { useQueryClient } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { useAddPeer, useCompanies, useCompanySearch, useJob, usePeers, useRemovePeer } from '../../api/companies.ts'
import { Panel } from '../../ui/Panel.tsx'
import { Button, IconButton } from '../../ui/Button.tsx'
import { Status } from '../../ui/Status.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { Field } from '../../ui/Field.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'

const TYPING_PAUSE_MS = 300

export function PeersEditor({ ticker }: { ticker: string }) {
  const peers = usePeers(ticker)
  const companies = useCompanies().data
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
    <Panel title="Edit peers" as="h3">
      {peers.isPending && <Skeleton label="Loading peers" />}
      {peers.isError && (
        <Notice role="alert" tone="loss">
          The peers could not be read: {peers.error.message} <Button onClick={() => peers.refetch()}>Try again</Button>
        </Notice>
      )}
      {peers.data?.length === 0 && <Notice>No peer yet.</Notice>}
      <ul className="mb-2 grid gap-x-6 text-control medium:grid-cols-2 empty:hidden">
        {linked.map((peer) => (
          <li key={peer} className="flex items-center gap-2 border-t border-rule">
            <span className="min-w-12 font-medium">{peer}</span>
            <span className="min-w-0 flex-1 text-caption text-secondary">
              {companies?.find((entry) => entry.ticker === peer)?.name}
            </span>
            {loads[peer] !== undefined && <PeerLoad ticker={ticker} jobId={loads[peer]} />}
            <IconButton
              icon={X}
              label={'Remove ' + peer}
              disabled={removePeer.isPending && removePeer.variables === peer}
              onClick={() => remove(peer)}
            />
          </li>
        ))}
      </ul>
      <div ref={field}>
        <Field
          label="Find a peer"
          hideLabel
          type="search"
          placeholder="Find a peer"
          className="max-w-md"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </div>
      {search.isLoading && (
        <Notice>
          <Skeleton label="Searching" />
        </Notice>
      )}
      {search.isError && (
        <Notice role="alert" tone="loss">
          The search failed: {search.error.message}
        </Notice>
      )}
      {search.data?.length === 0 && <Notice role="status">No company at the SEC matches “{query}”.</Notice>}
      <ul>
        {offered.map((match) => (
          <li
            key={match.ticker}
            className="flex flex-wrap items-center justify-between gap-3 border-t border-rule py-2"
          >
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
        <Notice role="alert" tone="loss">
          {failure.message}
        </Notice>
      )}
    </Panel>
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
    <span aria-live="polite" className="flex flex-wrap items-center gap-2 text-caption text-secondary">
      {job.status === 'failed' ? (
        <Text kind="problem">The load failed: {job.error}</Text>
      ) : (
        <>
          <Status status={job.status === 'running' ? 'running' : 'waiting'} />
          {job.progress}
        </>
      )}
    </span>
  )
}
