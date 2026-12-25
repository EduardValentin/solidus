import { useArrangeLayout, usePanelData, type Panel, type PeriodType } from '../../api/panels.ts'
import { hasOnlyWords } from '../../panels/frame/PanelBody.tsx'
import { PanelFrame } from '../../panels/frame/PanelFrame.tsx'
import { useLevel } from '../../panels/frame/useLevel.ts'
import { gridPlace } from './gridPlace.ts'

type Props = { ticker: string; panel: Panel; columns: number; hero: boolean; periodType: PeriodType }

/** One panel of the page: reads its data, holds its level and saves a change of it for this company. */
export function PanelSlot({ ticker, panel, columns, hero, periodType }: Props) {
  const { data, error, refetch } = usePanelData(ticker, panel.id, periodType)
  const arrange = useArrangeLayout(ticker)
  const { level, choose, error: saveError } = useLevel(panel.level, (next) =>
    arrange.mutateAsync({ panels: [{ panel_id: panel.id, level: next }] }),
  )

  return (
    <div {...gridPlace(panel.sizes[level], columns, hasOnlyWords(panel, data))}>
      <PanelFrame
        ticker={ticker}
        panel={panel}
        level={level}
        data={data}
        error={error}
        onRetry={() => refetch()}
        onLevel={choose}
        saveError={saveError}
        hero={hero}
      />
    </div>
  )
}
