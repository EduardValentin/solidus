import {
  ArrowRight,
  BookOpen,
  ChartColumn,
  Ellipsis,
  Expand,
  Info,
  LayoutGrid,
  MessageCircle,
  Plus,
  RefreshCw,
  Search,
  Star,
  Trash2,
} from 'lucide-react'
import { useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import { Bar, CartesianGrid, ComposedChart, LabelList, Line, ResponsiveContainer, XAxis, YAxis } from 'recharts'

import { Button, ButtonLink, IconButton } from '../ui/Button.tsx'
import { ChartFrame, ChartTooltip, Legend, RangeTrigger, type ChartSeries } from '../ui/ChartFrame.tsx'
import { Check } from '../ui/Check.tsx'
import { CellWords,DataTable } from '../ui/DataTable.tsx'
import { Facts } from '../ui/Facts.tsx'
import { Dialog } from '../ui/Dialog.tsx'
import { Disclosure } from '../ui/Disclosure.tsx'
import { Field, Select } from '../ui/Field.tsx'
import { ListRow, RecordList } from '../ui/ListRow.tsx'
import { RowTable } from '../ui/RowTable.tsx'
import { Menu } from '../ui/Menu.tsx'
import { Meter } from '../ui/Meter.tsx'
import { MiniBars } from '../ui/MiniBars.tsx'
import { Page,Reading } from '../ui/Page.tsx'
import { CompanyIndex,CompanyLayout,SubjectPicker } from '../pages/company/CompanyLayout.tsx'
import { Panel, SectionHeading } from '../ui/Panel.tsx'
import { SegmentedControl } from '../ui/SegmentedControl.tsx'
import { Change, Stat, StatStrip } from '../ui/Stat.tsx'
import { Skeleton, State } from '../ui/State.tsx'
import { Status, statuses, type StatusName } from '../ui/Status.tsx'
import { NavTabs, Tabs } from '../ui/Tabs.tsx'
import { Notice } from '../ui/Notice.tsx'
import { Timeline } from '../ui/Timeline.tsx'
import { ToastProvider, useToast } from '../ui/Toast.tsx'
import { Comparison } from '../ui/Comparison.tsx'
import { ConfirmDialog } from '../ui/ConfirmDialog.tsx'
import { NavList } from '../ui/NavList.tsx'
import { PinnedControls } from '../ui/PinnedControls.tsx'
import { TitleWithState } from '../ui/TitleWithState.tsx'
import { Cite, Prose } from '../ui/Prose.tsx'
import { SortableList, SortableRow } from '../ui/SortableRow.tsx'
import { useReturnFocus } from '../ui/useReturnFocus.ts'

const subjects = [
  { label: 'Overview', icon: LayoutGrid, to: '?view=company' },
  { label: 'Growth & returns', icon: ChartColumn, to: '?view=growth' },
  { label: 'Research', icon: BookOpen, to: '?view=reading', divider: true },
  { label: 'Questions', icon: MessageCircle, to: '?view=questions' },
]
const history = [
  { year: '2021', sales: 28, margin: 12, amount: '$28M', percent: '12%' },
  { year: '2022', sales: 35, margin: 16, amount: '$35M', percent: '16%' },
  { year: '2023', sales: 32, margin: 11, amount: '$32M', percent: '11%' },
  { year: '2024', sales: 43, margin: 15, amount: '$43M', percent: '15%' },
  { year: '2025', sales: 51, margin: 18, amount: '$51M', percent: '18%' },
]
const series: ChartSeries[] = [
  {
    label: 'Revenue',
    key: 'sales',
    swatch: (
      <svg aria-hidden className="size-3 shrink-0 fill-series" viewBox="0 0 12 12">
        <rect width="12" height="12" rx="2" />
      </svg>
    ),
  },
  { label: 'Net margin', key: 'margin', swatch: <span aria-hidden className="w-5 shrink-0 border-t-2 border-dashed border-teal" /> },
]
const trend = history.map((item) => item.sales)
const options = (values: string[]) => values.map((value) => ({ value, label: value }))
const actions = 'flex flex-wrap items-center gap-2'
const stack = 'grid min-w-0 content-start gap-4'
const split = 'grid min-w-0 gap-3 medium:grid-cols-2 medium:gap-4'

function Actions() {
  const toast = useToast()
  const input = useRef<HTMLInputElement>(null)
  const [pressed, setPressed] = useState(true)
  const [open, setOpen] = useState(false)
  const verbs = { primary: 'Save', secondary: 'Cancel', plain: 'View', destructive: 'Delete' } as const
  return (
    <Panel title="Buttons">
      <div className={stack}>
        <div className="grid grid-cols-3 items-center gap-x-2 gap-y-4 wide:grid-cols-5">
          {['Rest', 'Hover', 'Press', 'Focus', 'Off'].map((state) => (
            <span
              key={state}
              className={
                state === 'Hover' || state === 'Press'
                  ? 'hidden text-center text-caption text-quiet wide:block'
                  : 'text-center text-caption text-quiet'
              }
            >
              {state}
            </span>
          ))}
          {Object.entries(verbs).map(([key, verb]) => {
            const variant = key as keyof typeof verbs
            return (
              <div key={key} className="contents">
                <Button variant={variant} onClick={() => toast(verb)}>
                  {verb}
                </Button>
                <Button variant={variant} className="max-wide:hidden" data-hover="" onClick={() => toast(verb)}>
                  {verb}
                </Button>
                <Button variant={variant} className="max-wide:hidden" data-pressed="" onClick={() => toast(verb)}>
                  {verb}
                </Button>
                <Button variant={variant} data-focus-visible="" onClick={() => toast(verb)}>
                  {verb}
                </Button>
                <Button variant={variant} disabled>
                  {verb}
                </Button>
              </div>
            )
          })}
        </div>
        <div className={actions}>
          <IconButton icon={Star} label="Favourite" pressed={pressed} onClick={() => setPressed(!pressed)} />
          <IconButton icon={Search} label="Find a figure" onClick={() => setOpen(true)} />
          <IconButton icon={Trash2} label="Remove example" variant="destructive" onClick={() => toast('Removed')} />
          <IconButton icon={Star} label="Unavailable" disabled />
          <Menu
            trigger={<IconButton icon={Ellipsis} label="Company actions" />}
            title="Company actions"
            items={[
              { label: 'Favourite', icon: Star, selected: pressed, onSelect: () => setPressed(!pressed) },
              { label: 'Refresh', icon: RefreshCw, onSelect: () => toast('Refreshed') },
              { label: 'Arrange panels', icon: LayoutGrid, unavailable: true, onSelect: () => {} },
              { label: 'Companies', icon: ArrowRight, to: '/', divider: true },
            ]}
          />
        </div>
        <div className={actions}>
          <Button variant="primary" icon={Plus} onClick={() => setOpen(true)}>
            Add company
          </Button>
          <Button pending>Saving</Button>
          <ButtonLink variant="plain" to="?view=reading" trailing={ArrowRight}>
            Research
          </ButtonLink>
        </div>
      </div>
      <Dialog
        title="Find a company"
        initialFocus={input}
        open={open}
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="plain" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                setOpen(false)
                toast('Company added')
              }}
            >
              Add company
            </Button>
          </>
        }
      >
        <Field ref={input} type="search" label="Name or ticker" defaultValue="Quarry Finch Works" />
      </Dialog>
    </Panel>
  )
}

function Fields() {
  const [detail, setDetail] = useState('Trend')
  return (
    <Panel title="Fields">
      <div className="grid gap-3">
        <Field type="search" label="Name or ticker" hideLabel placeholder="Name or ticker" />
        <div className="grid grid-cols-2 gap-3">
          <Select label="From">
            <option>FY2021</option>
            <option>FY2022</option>
          </Select>
          <Field type="number" label="Budget" unit="USD" defaultValue={25} />
          <Field label="Budget ($)" defaultValue="51" error="Maximum $50" />
          <Field label="Company" disabled defaultValue="QZRX" />
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <Check label="Needs attention" defaultChecked />
          <Check label="All" mixed />
          <Check label="Waiting" disabled />
        </div>
        <SegmentedControl
          label="Detail"
          equal
          options={options(['Glance', 'Trend', 'All data'])}
          value={detail}
          onChange={setDetail}
        />
        <Disclosure title="More fields">
          <div className={stack}>
            <Field label="Question" type="textarea" rows={3} />
            <Field label="Period" readOnly value="FY2025" />
            <Select label="Template" loading />
            <Select label="Case" disabled>
              <option>Base</option>
            </Select>
            <Select label="Destination" error="Choose a destination">
              <option>None</option>
            </Select>
            <Check type="radio" name="choice" label="Annual" defaultChecked />
            <Check type="radio" name="choice" label="Quarterly" detail="Last four quarters" />
            <SegmentedControl
              label="Interval"
              value="Annual"
              options={[
                { value: 'Annual', label: 'Annual' },
                { value: 'Quarterly', label: 'Quarterly', disabled: true },
              ]}
              onChange={() => {}}
            />
          </div>
        </Disclosure>
      </div>
    </Panel>
  )
}

function Navigation() {
  const [active, setActive] = useState('index')
  return (
    <Panel title="Navigation">
      <div className={stack}>
        <NavTabs
          label="Pages"
          items={[
            { value: 'reports', label: 'Reports', to: '/system' },
            { value: 'judgments', label: 'Judgments', to: '?view=reading' },
          ]}
          value="reports"
          end={<Button variant="plain">Contents</Button>}
        />
        <Tabs
          label="Navigation"
          items={[
            { value: 'index', label: 'Index', content: <CompanyIndex current="Overview" subjects={subjects} /> },
            {
              value: 'subjects',
              label: 'Subject picker',
              content: <SubjectPicker current="Overview" subjects={subjects} />,
            },
          ]}
          value={active}
          onChange={setActive}
        />
      </div>
    </Panel>
  )
}

function Feedback() {
  const toast = useToast()
  return (
    <Panel title="Status">
      <div className={stack}>
        <div className="flex flex-wrap gap-x-4 gap-y-3">
          {(Object.keys(statuses) as StatusName[]).map((status) => (
            <Status key={status} status={status} period={status === 'needs_renewal' ? 'FY2025' : undefined} />
          ))}
          <Status status="done" iconOnly />
        </div>
        <Notice tone="warn">Waiting for the next filing.</Notice>
        <Disclosure title="Source notes" meta="FY2025">
          Fiscal year ended 31 December.
        </Disclosure>
        <Disclosure title="Confirmations and errors">
          <div className={stack}>
            <Notice>Data as of 31 December.</Notice>
            <Notice tone="gain">Template saved.</Notice>
            <Notice tone="loss" action={<Button onClick={() => toast('Retried')}>Retry</Button>}>
              Could not refresh.
            </Notice>
            <Button onClick={() => toast('Template saved')}>Show toast</Button>
          </div>
        </Disclosure>
      </div>
    </Panel>
  )
}

function Figures({ recent = history }: { recent?: typeof history }) {
  const [info, setInfo] = useState(false)
  const periods = recent.toReversed()
  return (
    <>
      <DataTable
        caption="Income by year"
        unit="USD"
        columns={periods.map((p, index) => ({ key: p.year, label: 'FY' + p.year, latest: index === 0 }))}
        rows={[
          {
            key: 'revenue',
            label: 'Revenue',
            values: Object.fromEntries(periods.map(p=>[p.year,p.amount])),
            info: <IconButton label="Explain revenue" icon={Info} onClick={() => setInfo(true)} />,
          },
          { key: 'margin', label: 'Net margin', values: Object.fromEntries(periods.map(p=>[p.year,p.percent])) },
          { key: 'other', group: 'Cash flow' },
          { key: 'investing', label: 'Investing cash flow', values: {2025:'−$150M',2024:'−$10M',2023:'−$3M',2022:'$0',2021:null} },
          { key: 'buyback', label: 'Share repurchases', values: {2025:<CellWords>not reported</CellWords>,2024:'−$2M',2023:'$0',2022:'−$1M',2021:null} },
        ]}
        notes={<Disclosure title="Notes">Year ended 31 December. USD in millions.</Disclosure>}
      />
      <Dialog open={info} title="Revenue" onClose={() => setInfo(false)}>
        Sales before costs.
      </Dialog>
    </>
  )
}

type PlotProps = {
  enlarged?: boolean
  hidden: string[]
  setHidden: (hidden: string[]) => void
  years: string
  setYears: (years: string) => void
}

function Plot({ enlarged, hidden, setHidden, years, setYears }: PlotProps) {
  const [layer, setLayer] = useState('')
  const [draft, setDraft] = useState(years)
  const recent = history.slice(-parseInt(years))
  const close = () => setLayer('')
  const axis = { fill: 'var(--color-quiet)', fontSize: 12 }
  return (
    <>
      <ChartFrame
        enlarged={enlarged}
        legend={<Legend series={series} hidden={hidden} onChange={setHidden} />}
        range={
          <RangeTrigger
            range={years === '1Y' ? 'FY2025' : 'FY' + recent[0].year + ' – FY2025'}
            onOpen={() => {
              setDraft(years)
              setLayer('Chart range')
            }}
          />
        }
        inspection={
          <Button variant="plain" onClick={() => setLayer('Inspect')}>
            Inspect
          </Button>
        }
      >
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={recent} margin={{ top: 24, left: 0, right: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-rule)" strokeDasharray="3 4" />
            <XAxis dataKey="year" tick={axis} tickLine={false} stroke="var(--color-edge)" />
            <YAxis width={42} tick={axis} tickLine={false} axisLine={false} tickFormatter={(v) => '$' + v + 'M'} />
            <YAxis
              yAxisId="right"
              domain={[0, 30]}
              width={34}
              orientation="right"
              tick={axis}
              tickLine={false}
              axisLine={false}
              unit="%"
            />
            <Bar
              dataKey="sales"
              fill="var(--color-series)"
              maxBarSize={44}
              isAnimationActive={false}
              hide={hidden.includes('sales')}
            >
              <LabelList dataKey="amount" position="top" fontSize={12} fill="var(--color-ink)" />
            </Bar>
            <Line
              dataKey="margin"
              dot={false}
              yAxisId="right"
              stroke="var(--color-canvas)"
              strokeWidth={4}
              isAnimationActive={false}
              hide={hidden.includes('margin')}
            />
            <Line
              dataKey="margin"
              dot={{ fill: 'var(--color-teal)', stroke: 'var(--color-canvas)' }}
              yAxisId="right"
              stroke="var(--color-teal)"
              strokeDasharray="6 4"
              strokeWidth={2}
              isAnimationActive={false}
              hide={hidden.includes('margin')}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </ChartFrame>
      <Dialog
        open={!!layer}
        title={layer}
        onClose={close}
        footer={
          layer === 'Chart range' && (
            <>
              <Button onClick={close}>Cancel</Button>
              <Button
                variant="primary"
                onClick={() => {
                  setYears(draft)
                  close()
                }}
              >
                Apply range
              </Button>
            </>
          )
        }
      >
        {layer === 'Chart range' ? (
          <SegmentedControl
            label="Latest"
            equal
            options={options(['1Y', '3Y', '5Y'])}
            value={draft}
            onChange={setDraft}
          />
        ) : (
          <Figures recent={recent} />
        )}
      </Dialog>
    </>
  )
}

function Charts() {
  const [hidden, setHidden] = useState<string[]>([])
  const [years, setYears] = useState('5Y')
  const view = { hidden, setHidden, years, setYears }
  const [open, setOpen] = useState(false)
  return (
    <>
      <div className={split}>
        <Panel
          title="Revenue & margin"
          inset="flush"
          actions={<IconButton label="Expand revenue" icon={Expand} onClick={() => setOpen(true)} />}
        >
          <Plot {...view} />
        </Panel>
        <Panel title="Income" meta="Annual" inset="flush">
          <Figures />
        </Panel>
      </div>
      <Dialog open={open} wide title="Revenue & margin" onClose={() => setOpen(false)}>
        <Plot {...view} enlarged />
      </Dialog>
    </>
  )
}

function RunRecord() {
  const remember = useReturnFocus('gallery', true)
  return (
    <Panel
      title="Run record"
      actions={
        <ButtonLink variant="plain" to="?view=company&from=record" onClick={() => remember('?view=company&from=record')}>
          Open and return
        </ButtonLink>
      }
    >
      <div className="grid gap-4">
        <Meter label="Estimate" words="$0.42 of $3.00" value={0.42} max={3} />
        <Facts facts={[['Started', '26 Dec 2025, 11:00'], ['Ended', '26 Dec 2025, 11:40']]} />
        <Timeline
          entries={[
            { key: 1, at: '2025-12-26T11:00:00Z', action: 'Read a document', target: 'QZRX' },
            { key: 2, at: '2025-12-26T11:01:00Z', action: 'Saved a section', target: 'Business', detail: 'Accepted.' },
            { key: 3, at: '2025-12-26T11:02:00Z', action: 'Search failed', failed: true },
          ]}
        />
      </div>
    </Panel>
  )
}

function Rows() {
  const [favourite, setFavourite] = useState(false)
  return (
    <>
      <RowTable
        label="Example companies"
        columns={[
          { key: 'favourite', head: 'Favourite', unseenHead: true, stacked: 'lead' },
          { key: 'company', head: 'Company', share: 2, stacked: 'title' },
          { key: 'trend', head: 'Revenue · 5Y', stacked: 'middle', align: 'end' },
          { key: 'revenue', head: 'Revenue', share: 1, stacked: 'end', align: 'end', stackedHead: 'Revenue' },
          { key: 'depth', head: 'Depth', share: 1, stacked: 'below', secondary: true },
          { key: 'status', head: 'Status', share: 1, stacked: 'belowEnd' },
        ]}
        rows={[
          {
            key: 'QZRX',
            to: '?view=company',
            cells: {
              favourite: (
                <IconButton
                  icon={Star}
                  label="Favourite QZRX"
                  pressed={favourite}
                  onClick={() => setFavourite(!favourite)}
                />
              ),
              company: (
                <>
                  <span className="block text-body font-medium">QZRX</span>
                  <span className="block text-caption text-secondary">Quarry Finch Works</span>
                </>
              ),
              trend: <MiniBars values={trend} className="w-16" />,
              revenue: '$51M',
              depth: 'Researched',
              status: <Status status="gaps" />,
            },
            note: <Notice tone="warn">Waiting for the next filing.</Notice>,
          },
        ]}
      />
      <Panel title="Lists" footer="Fiscal year ended 31 December 2025">
        <RecordList frame="plain">
          <ListRow
            title="Financial statements"
            detail="FY2025"
            trailing={
              <ButtonLink variant="plain" to="?view=company">
                View
              </ButtonLink>
            }
          />
        </RecordList>
      </Panel>
    </>
  )
}

function LongForms() {
  const [confirming, setConfirming] = useState(false)
  const [shown, setShown] = useState('Base')
  const names = ['Revenue', 'Net margin']
  return (
    <div className={split}>
      <Panel title="Arranging" actions={<Button onClick={() => setConfirming(true)}>Confirm</Button>}>
        <div className={stack}>
          <SortableList aria-label="Panels">
            {names.map((name, index) => (
              <SortableRow
                key={name}
                title={name}
                index={index}
                count={names.length}
                selected={index === 0}
                offset={null}
                destination={false}
                handleProps={{}}
                onPick={() => {}}
                onOpen={() => {}}
                onMove={() => {}}
              />
            ))}
          </SortableList>
          <RecordList aria-label="Saved records">
            <ListRow title="Standard" detail="Default · 30 panels" />
            <ListRow title="Dividend companies" detail="8 panels" />
          </RecordList>
        </div>
        <ConfirmDialog
          open={confirming}
          title="Delete template"
          action="Delete"
          destructive
          onConfirm={() => setConfirming(false)}
          onClose={() => setConfirming(false)}
        >
          Two companies follow it.
        </ConfirmDialog>
      </Panel>
      <Panel title="Long reading">
        <div className={stack}>
          <NavList
            label="Contents"
            current="verdict"
            items={[
              { key: 'verdict', label: 'Verdict', to: '?view=reading' },
              { key: 'risks', label: 'Risks', to: '?view=reading' },
            ]}
          />
          <Prose>
            <p>
              Sales rose while margins held. <Cite>[Annual report]</Cite>
            </p>
          </Prose>
        </div>
      </Panel>
      <Panel title="Side by side">
        <PinnedControls
          controls={
            <SegmentedControl label="Shown case" options={options(['Bull', 'Base', 'Bear'])} value={shown} onChange={setShown} />
          }
        >
          <Comparison
            caption="Example cases"
            columns={[
              { key: 'bull', label: 'Bull', tone: 'gain' },
              { key: 'base', label: 'Base' },
              { key: 'bear', label: 'Bear', tone: 'loss' },
            ]}
            rows={[
              { label: 'Annual return', values: ['+12.0%', '+8.4%', '−2.0%'] },
              { label: 'EPS', values: ['$2.60', '$2.40', '$1.90'] },
            ]}
          />
        </PinnedControls>
      </Panel>
      <State framed kind="empty" action={<Button variant="primary">Propose a projection</Button>}>
        No projection yet.
      </State>
    </div>
  )
}

function States() {
  return (
    <div className={split}>
      <Panel title="Loading">
        <Skeleton label="Loading projection" />
        <SectionHeading size="group" title="Inspection" />
        <ChartTooltip
          period="FY2025"
          values={[
            { ...series[0], value: '$51M' },
            { ...series[1], value: '18%' },
            { key: 'assumed', label: 'Projected', swatch: <span aria-hidden className="w-5 shrink-0 border-t-2 border-warn" />, value: '$55M' },
          ]}
        />
      </Panel>
      <Panel title="States">
        <Disclosure title="Empty" open>
          <State kind="empty" action={<ButtonLink to="?view=company">Add peer</ButtonLink>}>
            No peers
          </State>
        </Disclosure>
        <Disclosure title="Loading">
          <State kind="loading">Loading comparisons</State>
        </Disclosure>
        <Disclosure title="Failure">
          <State kind="failure">Could not load</State>
        </Disclosure>
        <Disclosure title="No match">
          <State kind="unmatched">No matching questions</State>
        </Disclosure>
        <Disclosure title="Unavailable">
          <State kind="unavailable">No figures</State>
        </Disclosure>
        <Disclosure title="Stale">
          <State kind="stale">Last refreshed 12 June</State>
        </Disclosure>
        <Disclosure title="Not written" />
        <Disclosure title={<TitleWithState restated title="Cash flow" state={<Status status="watch" />} />}>
          <Status status="watch" />
        </Disclosure>
      </Panel>
    </div>
  )
}

export default function SystemPage() {
  return (
    <ToastProvider>
      <Gallery />
    </ToastProvider>
  )
}

function Gallery() {
  const [params] = useSearchParams()
  const view = params.get('view')
  const [gaps, setGaps] = useState(false)
  const [search, setSearch] = useState(false)
  const toast = useToast()
  if (view === 'reading' || view === 'questions')
    return (
      <Page
        layout="reading"
        title={view === 'reading' ? 'Research' : 'Questions'}
        actions={<ButtonLink to="/system">System</ButtonLink>}
      >
        <Reading>
          <SectionHeading title="Quarry Finch Works" />
          <p>Income and cash flow, fiscal 2025.</p>
        </Reading>
      </Page>
    )
  if (view)
    return (
      <Page
        title="QZRX"
        meta="Quarry Finch Works"
        layout="wide"
        actions={<ButtonLink to="/system">System</ButtonLink>}
      >
        <CompanyLayout
          current={view === 'growth' ? 'Growth & returns' : 'Overview'}
          subjects={subjects}
          controls={<Status status="fine" />}
          onSearch={() => setSearch(true)}
        >
          <Charts />
        </CompanyLayout>
        <Dialog open={search} title="Find a figure" onClose={() => setSearch(false)}>
          <Field label="Figure" type="search" />
        </Dialog>
      </Page>
    )
  return (
    <Page
      title="Solidus"
      actions={
        <ButtonLink to="?view=company" variant="plain" trailing={ArrowRight}>
          Company
        </ButtonLink>
      }
    >
      <div className={stack}>
        <StatStrip>
          <Stat
            label="Revenue"
            value="$51M"
            trend={trend}
            comparison={
              <Change tone="gain" basis="FY2024">
                +18.6%
              </Change>
            }
            onOpen={() => toast('Revenue · FY2025')}
          />
          <Stat
            label="Net margin"
            value="18.0%"
            trend={history.map((item) => item.margin)}
            comparison={
              <Change tone="gain" basis="FY2024">
                ↑ from 15%
              </Change>
            }
          />
          <Stat
            label="EPS"
            fullLabel="Earnings per share"
            value="$1.86"
            comparison={
              <Change tone="loss" basis="FY2024">
                −5.3%
              </Change>
            }
          />
          <Stat label="Free cash flow" value={null} onOpen={() => setGaps(true)} />
        </StatStrip>
        <div className={split}>
          <Actions />
          <Fields />
          <Navigation />
          <Feedback />
        </div>
        <Charts />
        <Rows />
        <RunRecord />
        <LongForms />
        <States />
      </div>
      <Dialog open={gaps} title="Free cash flow" onClose={() => setGaps(false)}>
        <Notice tone="warn">Capital expenditure was not reported for FY2025.</Notice>
      </Dialog>
    </Page>
  )
}
