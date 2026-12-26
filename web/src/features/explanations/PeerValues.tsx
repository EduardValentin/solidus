import type { FigureExplanation } from '../../api/explanations.ts'
import { CellWords, DataTable } from '../../ui/DataTable.tsx'
import { SectionHeading } from '../../ui/Panel.tsx'
import { withUnit } from './withUnit.ts'

type Peer = FigureExplanation['peers'][number]

export function PeerValues({ unit, peers }: { unit: string; peers: Peer[] }) {
  return (
    <section>
      <div className="mt-4 mb-1">
        <SectionHeading as="h4" size="group" title="Peers" />
      </div>
      <DataTable
        unit="Peer"
        caption="Peer values"
        columns={[{ key: 'value', label: 'Value' }]}
        rows={peers.map((peer) => ({
          key: peer.company,
          label: peer.name + ' (' + peer.company + ')',
          values: { value: peerValue(peer, unit) },
        }))}
      />
    </section>
  )
}

function peerValue({ value, text, fiscal_year, missing }: Peer, unit: string) {
  if (value === null || text === null) return missing && <CellWords>{missing}</CellWords>
  return `${withUnit(text, unit)} (FY${fiscal_year})`
}
