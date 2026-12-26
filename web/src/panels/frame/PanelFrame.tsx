import { Ellipsis, Info, Maximize2, PanelsTopLeft, ScanSearch } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import type { To } from 'react-router'

import type { Level, Panel as Definition, PanelData } from '../../api/panels.ts'
import { ExplanationContent, type ExplainTarget } from '../../explanations/ExplainControl.tsx'
import { descriptionOf, shownPeriodType } from '../../explanations/shownPeriodType.ts'
import { Button, ButtonLink, IconButton } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Menu, type MenuItem } from '../../ui/Menu.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { useIsPhone } from '../../ui/useIsPhone.ts'
import { Text } from '../../ui/Text.tsx'
import { ChartDialogs } from '../chart/chartDialogs.ts'
import { rangeWords } from '../chart/chartRange.ts'
import { DetailChoice } from './DetailChoice.tsx'
import { AllGaps, NotesList, notesFor } from './PanelNotes.tsx'
import { Glance, GlanceSkeleton } from './Glance.tsx'
import { Headline } from './Headline.tsx'
import { periodsAt } from './levels.ts'
import { drawsPlot, NotAvailable, PanelBody, type BodyProps } from './PanelBody.tsx'

type Props = BodyProps & {
  ticker: string
  onLevel: (level: Level) => void
  saveError?: string | null
  mark?: string | null
  actions?: MenuItem[]
  markers?: ReactNode
  renewal?: ReactNode
  arrange?: To
}

export function PanelFrame(props: Props) {
  const { ticker, mark, actions = [], markers, renewal, onLevel, saveError, arrange, ...body } = props
  const { panel, level, data } = body
  const [dialog, setDialog] = useState<'larger' | 'explain' | 'detail' | 'inspect'>()
  const narrow = useIsPhone()
  const plot = drawsPlot(panel, level, data)
  const menuInspect =
    narrow &&
    plot &&
    data &&
    (data.gap_notes?.length ||
      data.table?.notes.length ||
      data.series.some((each) => each.missing || each.points.some((point) => point.value === null)))
  const close = () => setDialog(undefined)
  const id = 'panel-' + panel.id
  const title = panel.title
  const detail = (dismiss: () => void) => (
    <DetailChoice
      label={title + ' detail'}
      level={level}
      onChoose={(next) => {
        dismiss()
        if (next !== level) onLevel(next)
      }}
    />
  )
  const notes =
    dialog === 'detail' && data && (data.unavailable || panel.broken || data.headline?.value === null)
      ? notesFor(data, level)
      : null
  const explain = () => setDialog('explain')
  const items: MenuItem[] = [{ label: 'Explain', icon: Info, onSelect: explain }]
  if (menuInspect) items.unshift({ label: 'Inspect', icon: ScanSearch, onSelect: () => setDialog('inspect') })
  if (arrange) items.push({ label: 'Arrange panel', icon: PanelsTopLeft, to: arrange })
  items.push(...actions)
  const compact = level === 'glance' && (data || panel.broken || !body.error)
  const status = mark && <Text kind="quiet">{mark}</Text>
  const error = saveError && <Notice tone="loss">{saveError}</Notice>
  return (
    <>
      {compact ? (
        <section id={id} tabIndex={-1} aria-label={title} className="flex min-w-0 flex-col bg-surface">
          {!data && !panel.broken ? (
            <GlanceSkeleton title={title} status={status} />
          ) : (
            <Glance
              title={title}
              status={status}
              data={panel.broken ? undefined : data}
              onOpen={() => setDialog('detail')}
            />
          )}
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
          meta={
            renewal ? (
              <>
                {mark}
                {renewal}
              </>
            ) : (
              mark
            )
          }
          inset="flush"
          actions={
            <>
              {markers}
              {plot && (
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
              />
            </>
          }
        >
          {error}
          <ChartDialogs
            value={{
              larger: dialog === 'larger' ? { onClose: close } : undefined,
              inspection: dialog === 'inspect' ? { onClose: close } : menuInspect ? 'menu' : undefined,
            }}
          >
            <PanelBody {...body} />
          </ChartDialogs>
        </Panel>
      )}
      {dialog === 'detail' && (
        <Dialog
          open
          title={title}
          onClose={close}
          footer={
            <>
              {(notes?.hasGaps || data?.headline?.value === null) && <AllGaps close={close} />}
              <Button icon={Info} variant="plain" onClick={explain}>
                Explain
              </Button>
              {arrange && (
                <ButtonLink variant="plain" to={arrange}>
                  Arrange panel
                </ButtonLink>
              )}
              {actions.map((action) =>
                'to' in action ? (
                  <ButtonLink key={action.label} variant="plain" icon={action.icon} to={action.to} onClick={close}>
                    {action.label}
                  </ButtonLink>
                ) : (
                  <div key={action.label} className="flex items-center gap-2">
                    <Button
                      variant="plain"
                      icon={action.icon}
                      unavailable={action.unavailable}
                      onClick={() => {
                        close()
                        action.onSelect()
                      }}
                    >
                      {action.label}
                    </Button>
                  </div>
                ),
              )}
            </>
          }
        >
          <div className="grid gap-3">
            {detail(close)}
            <DetailBody {...body} />
            {notes && <NotesList notes={notes} />}
          </div>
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
  if (!data || data.unavailable || panel.broken)
    return <NotAvailable reason={panel.broken ?? data?.unavailable ?? 'Not available for this company'} />
  const period = rangeWords(periodsAt(level, data.periods))
  const missing = data.headline?.value === null
  return (
    <>
      {period && (missing || !drawsPlot(panel, 'trend', data)) && (
        <Text as="p" kind="note">{period}</Text>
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
