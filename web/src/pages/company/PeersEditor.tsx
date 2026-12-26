import { Text } from '../../ui/Text.tsx'
import { useQueryClient } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { useAddPeer, useCompanies, useJob, usePeers, useRemovePeer } from '../../api/companies.ts'
import { CompanySearch } from '../../features/companies/CompanySearch.tsx'
import { JobStatus } from '../../features/jobs/JobStatus.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { IconButton } from '../../ui/Button.tsx'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Skeleton } from '../../ui/State.tsx'

export function PeersEditor({ ticker }: { ticker: string }) {
  const peers = usePeers(ticker)
  const companies = useCompanies().data
  const addPeer = useAddPeer(ticker)
  const removePeer = useRemovePeer(ticker)
  const [loads, setLoads] = useState<Record<string, number>>({})
  const search = useRef<HTMLInputElement>(null)

  const linked = peers.data ?? []

  function add(peer: string) {
    addPeer.mutateAsync(peer).then(
      ({ job }) => job && setLoads((current) => ({ ...current, [peer]: job.id })),
      () => {},
    )
  }

  // The pressed button leaves the page with its row, so the focus goes to the search field.
  function remove(peer: string) {
    search.current?.focus()
    removePeer.mutate(peer)
  }

  return (
    <Panel title="Edit peers" as="h3">
      <div className="grid gap-3">
        {peers.isPending && <Skeleton label="Loading peers" />}
        {peers.error && (
          <ReadFailure
            what="The peers"
            error={peers.error}
            onRetry={peers.refetch}
            retained={peers.data !== undefined}
          />
        )}
        {peers.data?.length === 0 && <Notice>No peer yet.</Notice>}
        {linked.length > 0 && (
          <RecordList frame="plain">
            {linked.map((peer) => (
              <ListRow
                key={peer}
                density="compact"
                title={peer}
                detail={companies?.find((entry) => entry.ticker === peer)?.name}
                note={loads[peer] !== undefined && <PeerLoad ticker={ticker} jobId={loads[peer]} />}
                trailing={
                  <IconButton
                    icon={X}
                    label={'Remove ' + peer}
                    disabled={removePeer.isPending && removePeer.variables === peer}
                    onClick={() => remove(peer)}
                  />
                }
              />
            ))}
          </RecordList>
        )}
        <CompanySearch
          input={search}
          label="Find a peer"
          placeholder="Find a peer"
          addLabel="Add peer"
          onAdd={(match, clear) => {
            clear()
            add(match.ticker)
          }}
          results={(matches) =>
            matches.map((match) => {
              const why = match.ticker === ticker ? 'This company' : linked.includes(match.ticker) && 'Already a peer'
              return why ? { match, action: false, note: <Text kind="quiet">{why}</Text> } : { match }
            })
          }
        />
        <Refusal error={addPeer.error ?? removePeer.error} />
      </div>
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
    <Text kind="note" as="div">
      <span aria-live="polite" className="flex flex-wrap items-center gap-2">
      {job.status === 'failed' ? (
        <Text kind="problem">The load failed: {job.error}</Text>
      ) : (
        <>
          <JobStatus jobs={[job]} />
          {job.progress}
        </>
      )}
      </span>
    </Text>
  )
}
