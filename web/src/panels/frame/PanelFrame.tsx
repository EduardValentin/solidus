import { Ellipsis, Info, Maximize2, PanelsTopLeft, TriangleAlert } from 'lucide-react'
import { createContext, useContext, useState, type ReactNode } from 'react'
import type { To } from 'react-router'

import type { Level, Panel as Definition, PanelData } from '../../api/panels.ts'
import { ExplanationContent, type ExplainTarget } from '../../features/explanations/ExplainControl.tsx'
import { descriptionOf, shownPeriodType } from '../../features/explanations/shownPeriodType.ts'
import { Button, ButtonLink, IconButton } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Menu, type MenuItem } from '../../ui/Menu.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { rangeWords } from '../chart/chartRange.ts'
import { chartViewKey, useChartView } from '../chart/chartViews.ts'
import { gapWords } from './gapNotes.ts'
import { Glance } from './Glance.tsx'
import { Headline } from './Headline.tsx'
import { LEVELS, periodsAt } from './levels.ts'
import { drawsPlot, PanelBody, type BodyProps } from './PanelBody.tsx'

export const OpenGaps = createContext<(() => void) | undefined>(undefined)
const options = LEVELS.map(({ name, level }) => ({ label: name, value: level }))

type Props = Omit<BodyProps, 'larger'> & {
  ticker: string
  onLevel: (level: Level) => void
  saveError?: string | null
  mark?: string | null
  controls?: ReactNode
  markers?: ReactNode
  renewal?: ReactNode
  arrange?: To
}

export function PanelFrame(props: Props) {
  const { ticker, mark, controls, markers, renewal, onLevel, saveError, arrange, ...body } = props
  const { panel, level, data } = body
  const [dialog, setDialog] = useState<'larger' | 'explain' | 'detail' | 'gaps'>()
  const { range } = useChartView(data ? chartViewKey(data) : '')
  const gap = data && gapWords(data, panel.type, level, range)
  const allGaps = useContext(OpenGaps)
  const close = () => setDialog(undefined)
  const id = 'panel-' + panel.id
  const title = panel.title
  const detail = (dismiss: () => void) => (
    <SegmentedControl
      label={title + ' detail'}
      options={options}
      value={level}
      equal
      onChange={(next) => {
        dismiss()
        onLevel(next)
      }}
    />
  )
  const notes = (
    <>
      {gap && <p className="text-control text-secondary">{gap}</p>}
      {allGaps && (
        <Button
          variant="plain"
          onClick={() => {
            close()
            allGaps()
          }}
        >
          All gaps
        </Button>
      )}
    </>
  )
  const explain = () => setDialog('explain')
  const items: MenuItem[] = [{ label: 'Explain', icon: Info, onSelect: explain }]
  if (arrange) items.push({ label: 'Arrange panel', icon: PanelsTopLeft, to: arrange })
  const compact = level === 'glance' && (data || panel.broken)
  const error = saveError && <Notice tone="concern">{saveError}</Notice>
  return (
    <>
      {compact ? (
        <section id={id} tabIndex={-1} aria-label={title} className="flex min-w-0 flex-col bg-surface">
          <Glance title={title} data={panel.broken ? undefined : data} onOpen={() => setDialog('detail')} />
          {mark && <span className="inset-panel pb-2 text-caption text-secondary">{mark}</span>}
          {markers && <div className="inset-panel flex flex-wrap gap-1 pb-2">{markers}</div>}
          {renewal}
          {error}
        </section>
      ) : (
        <Panel
          id={id}
          tabIndex={-1}
          as="h3"
          title={title}
          meta={mark}
          inset="flush"
          actions={
            <>
              {markers}
              {drawsPlot(panel, level, data) && (
                <IconButton
                  icon={Maximize2}
                  label={'Larger view of ' + title}
                  aria-haspopup="dialog"
                  onClick={() => setDialog('larger')}
                />
              )}
              <Menu
                title={title + ' actions'}
                trigger={<IconButton data-panel-actions="" label={title + ' actions'} icon={Ellipsis} />}
                header={(dismiss) => <div className="mb-2">{detail(dismiss)}</div>}
                items={items}
                footer={controls}
              />
            </>
          }
          footer={
            (gap || renewal || error) && (
              <>
                {gap && (
                  <Button icon={TriangleAlert} variant="plain" onClick={() => setDialog('gaps')}>
                    Data gaps
                  </Button>
                )}
                {renewal}
                {error}
              </>
            )
          }
        >
          <PanelBody {...body} larger={dialog === 'larger' ? { onClose: close } : undefined} />
        </Panel>
      )}
      {dialog === 'detail' && (
        <Dialog open title={title} onClose={close}>
          <div className="grid gap-3">
            {detail(close)}
            <DetailBody {...body} />
            {(gap || panel.broken || data?.unavailable || data?.headline?.value === null) && notes}
            <div className="flex flex-wrap gap-2">
              <Button icon={Info} onClick={explain}>
                Explain
              </Button>
              {controls}
              {arrange && (
                <ButtonLink variant="plain" to={arrange}>
                  Arrange panel
                </ButtonLink>
              )}
            </div>
          </div>
        </Dialog>
      )}
      {dialog === 'gaps' && (
        <Dialog open title={title + ' · Data gaps'} onClose={close}>
          {notes}
        </Dialog>
      )}
      {dialog === 'explain' && (
        <Dialog open title={title} onClose={close}>
          <ExplanationContent title={title} target={explainTarget(ticker, panel, data)} />
        </Dialog>
      )}
    </>
  )
}

function DetailBody(props: BodyProps) {
  const { panel, data, level } = props
  const trend = <PanelBody {...props} level="trend" />
  if (!data || data.unavailable || panel.broken) return trend
  const period = rangeWords(periodsAt(level, data.periods))
  const missing = data.headline?.value === null
  return (
    <>
      {period && (missing || !drawsPlot(panel, 'trend', data)) && (
        <p className="text-caption text-secondary">{period}</p>
      )}
      {data.headline && <Headline title={panel.title} headline={data.headline} />}
      {!missing && trend}
    </>
  )
}

/** A panel over one stored figure explains that figure; any other explains its type and lists its series. */
function explainTarget(ticker: string, panel: Definition, data: PanelData | undefined): ExplainTarget {
  const only = panel.type === 'figure' && panel.broken === null && data?.series.length === 1 ? data.series[0] : null
  if (!data || !only?.figure || only.missing !== null) return { kind: 'panel', ticker, panel, data }
  const periodType = descriptionOf(panel, only)?.period_type ?? shownPeriodType(data)
  return { kind: 'figure', ticker, figure: only.figure, periodType }
}
