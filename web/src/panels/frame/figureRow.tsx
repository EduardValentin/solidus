import type { ReactNode } from 'react'

import type { PanelSeries } from '../../api/panels.ts'
import { ExplainControl } from '../../features/explanations/ExplainControl.tsx'
import type { PanelProps } from '../registry.ts'
import { rowKey } from './rowKey.ts'

export function figureRow(
  ticker: string,
  periodType: string,
  figure: PanelSeries['figure'],
  label: string,
  { rowActions, rowMarkers }: Pick<PanelProps, 'rowMarkers' | 'rowActions'>,
  heading: ReactNode = label,
) {
  const key = figure && rowKey(figure)
  return {
    searchLabel: label.trim(),
    label: (
      <>
        {heading}
        {key && rowMarkers?.[key]}
      </>
    ),
    info: figure && (
      <ExplainControl
        label={label}
        target={{ kind: 'figure', ticker, periodType, figure }}
        action={key && rowActions?.[key]}
      />
    ),
  }
}
