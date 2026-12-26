import type { FigureExplanation } from '../../api/explanations.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { PART_HEADING } from './styles.ts'
import { withUnit } from './withUnit.ts'

type Peer = FigureExplanation['peers'][number]

export function PeerValues({ unit, peers }: { unit: string; peers: Peer[] }) {
  return (
    <section>
      <h4 className={PART_HEADING}>Peers</h4>
      <DataTable
        unit="Peer"
        caption="Peer values"
        columns={[{ key: 'value', label: 'Value' }]}
        rows={peers.map((peer) => ({
          key: peer.company,
          label: peer.name + ' (' + peer.company + ')',
          values: [peerValue(peer, unit)],
        }))}
      />
    </section>
  )
}

function peerValue({ value, text, fiscal_year, missing }: Peer, unit: string) {
  if (value === null || text === null) return missing
  return `${withUnit(text, unit)} (FY${fiscal_year})`
}
