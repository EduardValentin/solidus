import type { FigureExplanation } from '../../api/explanations.ts'
import { CELL, PART_HEADING, TABLE } from './styles.ts'
import { withUnit } from './withUnit.ts'

type Peer = FigureExplanation['peers'][number]

export function PeerValues({ unit, peers }: { unit: string; peers: Peer[] }) {
  return (
    <section>
      <h4 className={PART_HEADING}>Peers</h4>
      <table className={TABLE}>
        <thead className="text-muted">
          <tr>
            <th scope="col" className={CELL}>
              Peer
            </th>
            <th scope="col" className={CELL}>
              Value
            </th>
          </tr>
        </thead>
        <tbody>
          {peers.map((peer) => (
            <tr key={peer.company}>
              <th scope="row" className={`${CELL} font-label`}>
                {peer.name} ({peer.company})
              </th>
              <td className={CELL}>{peerValue(peer, unit)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

function peerValue({ value, text, fiscal_year, missing }: Peer, unit: string) {
  if (value === null || text === null) return missing
  return `${withUnit(text, unit)} (FY${fiscal_year})`
}
