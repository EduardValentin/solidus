import type { ReactNode } from 'react'

export function ReadingTable({ rows, cell }: { rows: string[][]; cell: (text: string) => ReactNode }) {
  return <div className="min-w-0 overflow-auto">
    <table className="w-full text-left text-control">
      <thead><tr>{rows[0].map((value, i) => <th key={i} scope="col" className="bg-tint p-3">{cell(value)}</th>)}</tr></thead>
      <tbody>{rows.slice(1).map((row, i) => <tr key={i}>
        {row.map((value, j) => <td key={j} className="border-b border-rule p-3 align-top">{cell(value)}</td>)}
      </tr>)}</tbody>
    </table>
  </div>
}
