import type { ReactNode } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { signedPercent, withMinusSign } from '../../ui/format.ts'
import { Change } from '../../ui/Stat.tsx'

type Props = { data: PanelData; members: NonNullable<PanelData['members']>; markOf: (member: string) => ReactNode }

export function Members({ data, members, markOf }: Props) {
  const comparedWith = members.find((each) => each.compared_with !== null)?.compared_with
  const period = data.headline?.last_known?.period ?? data.headline?.period ?? data.periods.at(-1)?.label
  return (
    <DataTable
      caption={data.title + ', members'}
      unit="Member"
      fit
      columns={[
        { key: 'period', label: period, fullLabel: period + ' (USD millions)', latest: true },
        { key: 'share', label: 'Share', fullLabel: 'Share of revenue' },
        { key: 'growth', label: comparedWith ? 'vs ' + comparedWith : 'YoY' },
      ]}
      rows={members.map(({ label, text, share_pct, growth_pct }) => {
        const words = growth_pct === null ? '' : signedPercent(growth_pct)
        return {
          key: label,
          label: (
            <span className="flex items-start">
              {markOf(label)}
              <span className="min-w-0">{label}</span>
            </span>
          ),
          values: [
            withMinusSign(text),
            share_pct === null ? null : withMinusSign(share_pct.toFixed(1) + '%'),
            words ? (
              <Change tone={words.startsWith('+') ? 'gain' : words.startsWith('−') ? 'loss' : 'neutral'}>
                {words}
              </Change>
            ) : null,
          ],
        }
      })}
    />
  )
}
