import type { ReactNode, Ref } from 'react'

import type { ModelUsage } from '../../api/usage.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { price, tokens } from './format.ts'

const MODEL_HEADINGS = ['Model', 'Input', 'Output', 'Cache read', 'Cache write', 'Estimated price']
export const TOKEN_COLUMNS = 5

const cell = 'border-b border-border p-10'
const nameCell = `${cell} sticky left-0 min-w-row-label max-w-label-limit whitespace-normal bg-panel text-left font-label`

type TableProps = {
  title: string
  note: string
  headings: string[]
  regionRef?: Ref<HTMLDivElement>
  children: ReactNode
}

/** One box holding one table, which scrolls sideways on its own. The last columns are one row per model. */
export function UsageTable({ title, note, headings, regionRef, children }: TableProps) {
  const [name, ...others] = headings

  return (
    <div className={boxStyle}>
      {/* A scrolling region has to take focus, or the keyboard cannot scroll it. */}
      {/* eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex */}
      <div ref={regionRef} role="region" aria-label={title} tabIndex={0} className="@container overflow-auto p-4">
        <table className="w-full border-separate border-spacing-0 text-right text-size-note whitespace-nowrap">
          <caption className="text-left whitespace-normal">
            <div className="sticky left-0 mb-10 w-[100cqw]">
              <h2>{title}</h2>
              <p className="mt-4 text-muted">{note}</p>
            </div>
          </caption>
          <thead className="text-muted">
            <tr>
              <th scope="col" className={nameCell}>
                {name}
              </th>
              {[...others, ...MODEL_HEADINGS].map((heading) => (
                <th key={heading} scope="col" className={`${cell} font-label`}>
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          {children}
        </table>
      </div>
    </div>
  )
}

type GroupProps = {
  name: string
  cells: ReactNode[]
  usage: ModelUsage[]
  estimatedUsd: number
}

/** A run or a total: its own cells span one row per model it used. */
export function UsageGroup({ name, cells, usage, estimatedUsd }: GroupProps) {
  const rows = usage.length || 1

  return (
    <tbody>
      {Array.from({ length: rows }, (_, row) => {
        const used = usage[row]
        return (
          <tr key={used?.model ?? 'none'}>
            {row === 0 && (
              <>
                <th scope="rowgroup" rowSpan={rows} className={nameCell}>
                  {name}
                </th>
                {cells.map((content, column) => (
                  <td key={column} rowSpan={rows} className={`${cell} text-left`}>
                    {content}
                  </td>
                ))}
              </>
            )}
            {used ? (
              <>
                <td className={`${cell} text-left`}>{used.model}</td>
                <td className={cell}>{tokens(used.input_tokens)}</td>
                <td className={cell}>{tokens(used.output_tokens)}</td>
                <td className={cell}>{tokens(used.cache_read_tokens)}</td>
                <td className={cell}>{tokens(used.cache_write_tokens)}</td>
              </>
            ) : (
              <td colSpan={TOKEN_COLUMNS} className={`${cell} text-left text-muted`}>
                No tokens used
              </td>
            )}
            {row === 0 && (
              <td rowSpan={rows} className={`${cell} font-heading text-newest`}>
                {price(estimatedUsd)}
              </td>
            )}
          </tr>
        )
      })}
    </tbody>
  )
}
