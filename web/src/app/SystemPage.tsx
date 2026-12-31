import { ReadingTable } from '../ui/ReadingTable.tsx'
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

import type { PanelData } from '../api/panels.ts'
import { StatementHistory } from '../panels/built-table/StatementHistory.tsx'
import { BarLine } from '../panels/bar-line/BarLine.tsx'
import { ChartDialogs } from '../panels/chart/chartDialogs.ts'
import { PricePerformance } from '../ui/PricePerformance.tsx'
import { PricePlot } from '../ui/PricePlot.tsx'
import { ActivityDot } from '../ui/Masthead.tsx'
import { FormDialog } from '../ui/FormDialog.tsx'
import { FilterBar } from '../ui/FilterBar.tsx'
import { ReadState, ReadFailure } from '../ui/ReadState.tsx'
import { Refusal } from '../ui/Refusal.tsx'
import { ShowMore } from '../ui/ShowMore.tsx'
import { Text, TextLink } from '../ui/Text.tsx'
import { WordButton } from '../ui/WordButton.tsx'
import { VisuallyHidden } from '../ui/VisuallyHidden.tsx'
import { Composer } from '../ui/Composer.tsx'
import { Button, ButtonLink, IconButton } from '../ui/Button.tsx'
import { ChartRanges } from '../ui/ChartRanges.tsx'
import { ChartTooltip, PanelSkeleton, type ChartSeries } from '../ui/ChartFrame.tsx'
import { Check, Choices } from '../ui/Check.tsx'
import { CellWords, DataTable } from '../ui/DataTable.tsx'
import { Facts } from '../ui/Facts.tsx'
import { Dialog, FullScreenDialog } from '../ui/Dialog.tsx'
import { Disclosure } from '../ui/Disclosure.tsx'
import { Field, Select } from '../ui/Field.tsx'
import { ListRow, RecordList } from '../ui/ListRow.tsx'
import { RowTable, WhenStacked, WhenColumns } from '../ui/RowTable.tsx'
import { Menu } from '../ui/Menu.tsx'
import { Meter } from '../ui/Meter.tsx'
import { MiniBars } from '../ui/MiniBars.tsx'
import { Page, Reading } from '../ui/Page.tsx'
import {
  CompanyIndex,
  CompanyLayout,
  SubjectPicker,
  PanelRow,
} from '../features/company/CompanyLayout.tsx'
import { Panel, SectionHeading } from '../ui/Panel.tsx'
import { SegmentedControl } from '../ui/SegmentedControl.tsx'
import { Change, Stat, StatStrip, StatSkeleton, StatPeriod } from '../ui/Stat.tsx'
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
import { Cite, CiteButton, Prose } from '../ui/Prose.tsx'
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
  {
    label: 'Net margin',
    key: 'margin',
    swatch: <span aria-hidden className="w-5 shrink-0 border-t-2 border-dashed border-teal" />,
  },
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
          <IconButton icon={Search} label="Search" onClick={() => setOpen(true)} />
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
  const [full, setFull] = useState(false)
  const [draft, setDraft] = useState('')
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
            <form onSubmit={(event) => { event.preventDefault(); setDraft('') }}>
              <Composer label="Question" placeholder="Ask about QZRX…" value={draft} onChange={setDraft} action="Send" />
            </form>
            <Button onClick={() => setFull(true)}>Full screen question</Button>
            <FullScreenDialog enabled open={full} label="Question" onClose={() => setFull(false)}>
              <form className="grid gap-4 p-4" onSubmit={(event) => { event.preventDefault(); setDraft(''); setFull(false) }}>
                <Button className="justify-self-end" onClick={() => setFull(false)}>Close</Button>
                <Composer label="Question" placeholder="Ask about QZRX…" value={draft} onChange={setDraft} action="Send" />
              </form>
            </FullScreenDialog>
            <Field label="Period" readOnly value="FY2025" />
            <Select label="Template" loading />
            <Select label="Case" disabled>
              <option>Base</option>
            </Select>
            <Select label="Destination" error="Choose a destination">
              <option>None</option>
            </Select>
            <Choices legend="Frequency">
              <Check type="radio" name="choice" label="Annual" defaultChecked />
              <Check type="radio" name="choice" label="Quarterly" detail="Last four quarters" />
            </Choices>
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

function Figures() {
  const [info, setInfo] = useState(false)
  const periods = history.toReversed()
  return (
    <>
      <DataTable
        caption="Income by year"
        unit="USD"
        columns={periods.map((p, index) => ({ key: p.year, label: 'FY' + p.year, latest: index === 0 }))}
        rows={[
          {
            key: 'revenue',
            label: (
              <StatementHistory
                columns={['', ...periods.map((p) => 'FY' + p.year)]}
                row={{
                  figure: null,
                  cells: [
                    { text: 'Revenue', value: null, unit: null },
                    ...example.series[0].points.toReversed().map(({ value, text }) => ({ value, text, unit: 'USD' })),
                  ],
                }}
              />
            ),
            values: Object.fromEntries(periods.map((p) => [p.year, p.amount])),
            info: <IconButton label="Explain revenue" icon={Info} onClick={() => setInfo(true)} />,
          },
          { key: 'margin', label: 'Net margin', values: Object.fromEntries(periods.map((p) => [p.year, p.percent])) },
          { key: 'other', group: 'Cash flow' },
          {
            key: 'investing',
            label: 'Investing cash flow',
            values: { 2025: '−$150M', 2024: '−$10M', 2023: '−$3M', 2022: '$0', 2021: null },
          },
          {
            key: 'buyback',
            label: 'Share repurchases',
            values: { 2025: <CellWords>not reported</CellWords>, 2024: '−$2M', 2023: '$0', 2022: '−$1M', 2021: null },
          },
        ]}
        notes={<Disclosure title="Notes">Year ended 31 December. USD in millions.</Disclosure>}
      />
      <Dialog open={info} title="Revenue" onClose={() => setInfo(false)}>
        Sales before costs.
      </Dialog>
    </>
  )
}

const example: PanelData = {
  panel_id: 1,
  company: 'QZRX',
  title: 'Revenue & margin',
  type: 'bar_line',
  period_type: 'FY',
  follows_period_switch: true,
  periods: history.map(({ year }) => ({
    fiscal_year: Number(year),
    fiscal_quarter: null,
    label: 'FY' + year,
    period_end: year + '-12-31',
    after_transition: null,
  })),
  more_periods: 0,
  series: series.map(({ key, label }) => ({
    key,
    label,
    unit: key === 'sales' ? 'USD' : 'percent',
    axis: key === 'sales' ? 'bar' : 'line',
    role: null,
    figure: null,
    missing: null,
    points: history.map(({ sales, margin }) => ({
      value: key === 'sales' ? sales * 1_000_000 : margin,
      text: key === 'sales' ? String(sales) : margin + '%',
      status: 'resolved',
    })),
  })),
  table: null,
  headline: null,
  members: null,
  gap: null,
  unavailable: null,
}

function PriceExample() {
  const days = ['2025-01-02', '2025-01-03', '2025-01-06', '2025-01-07', '2025-01-08', '2025-01-09']
  const [bounds, change] = useState({ start: 1, size: 5 })
  const view = { ...bounds, change, count: days.length, min: 2, reset: () => change({ start: 1, size: 5 }) }
  return (
    <Panel title="Daily close">
      <PricePlot history={{ days, close: [11, 12, 14, 12, 13, 15], averages: {} }} view={view} averages={[]} expanded={false} />
      <PricePerformance
        history={{ days, performance: { '1d': { start: 4, change_pct: 15.38 }, '5d': { start: 0, change_pct: 36.36 } } }}
        view={view}
      />
    </Panel>
  )
}

function Charts() {
  const [open, setOpen] = useState(false)
  return (
    <div className="@container">
      <PanelRow kind="pair">
        <Panel
          title={example.title}
          inset="flush"
          actions={<IconButton label="Expand revenue" icon={Expand} onClick={() => setOpen(true)} />}
        >
          <ChartDialogs value={{ larger: open ? { onClose: () => setOpen(false) } : undefined }}>
            <BarLine data={example} level="trend" stacked={false} />
          </ChartDialogs>
        </Panel>
        <Panel title="Income" meta="Annual" inset="flush">
          <Figures />
        </Panel>
      </PanelRow>
    </div>
  )
}

function RunRecord() {
  const remember = useReturnFocus('gallery', true)
  return (
    <Panel
      title="Run record"
      actions={
        <ButtonLink
          variant="plain"
          to="?view=company&from=record"
          onClick={() => remember('?view=company&from=record')}
        >
          Open and return
        </ButtonLink>
      }
    >
      <div className="grid gap-4">
        <Meter label="Estimate" words="$0.42 of $3.00" value={0.42} max={3} />
        <Facts
          facts={[
            ['Started', '26 Dec 2025, 11:00'],
            ['Ended', '26 Dec 2025, 11:40'],
          ]}
        />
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
                  <Text kind="strong" className="block">
                    QZRX
                  </Text>
                  <span className="block text-caption text-secondary">Quarry Finch Works</span>
                </>
              ),
              trend: <MiniBars values={trend} className="w-16" />,
              revenue: '$51M',
              depth: (
                <>
                  <WhenStacked>Researched</WhenStacked>
                  <WhenColumns>
                    Researched · <StatPeriod period="FY2025 Q4" />
                  </WhenColumns>
                </>
              ),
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
              <>
                <WordButton>Brand revenue growth</WordButton>
                <TextLink to="?view=company">View</TextLink>
              </>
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
              Sales rose while margins held. <Cite>[<CiteButton>Annual report</CiteButton>]</Cite>
            </p>
          </Prose>
          <ReadingTable rows={[['Period', 'Note'], ['Annual', 'Reported']]} cell={(text) => text} />
        </div>
      </Panel>
      <Panel title="Side by side">
        <PinnedControls
          controls={
            <SegmentedControl
              label="Shown case"
              options={options(['Bull', 'Base', 'Bear'])}
              value={shown}
              onChange={setShown}
            />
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
      <State framed kind="empty" action={<Button variant="primary">Propose projection</Button>}>
        No projection yet.
      </State>
    </div>
  )
}

function Workflows() {
  const [filter, setFilter] = useState({ onlyActive: false })
  const [more, setMore] = useState(true)
  const [name, setName] = useState('Growth')
  const [draft, setDraft] = useState<string>()
  const [failed, setFailed] = useState(true)
  const list = useRef<HTMLDivElement>(null)
  const retry = () => setFailed(false)
  return (
    <Panel title="Saved lists" actions={<Button onClick={() => setDraft(name)}>Rename list</Button>}>
      <div className={stack}>
        <FilterBar
          title="Filter lists"
          value={filter}
          reset={{ onlyActive: false }}
          onChange={setFilter}
          fields={({ value, onChange: change }) => (
            <Check
              label="Active only"
              checked={value.onlyActive}
              onChange={(event) => change({ onlyActive: event.target.checked })}
            />
          )}
        >
          <span className="inline-flex items-center gap-2">
            <ActivityDot />
            Active<VisuallyHidden> lists</VisuallyHidden>
          </span>
        </FilterBar>
        <div ref={list} tabIndex={-1}>
          <RecordList frame="plain">
            <ListRow title={name} detail="Active" />
            {!more && <ListRow title="Income" detail="Active" />}
            {!filter.onlyActive && <ListRow title="Retail" detail="Archived" />}
          </RecordList>
        </div>
        <ShowMore more={more} pending={false} target={list} onMore={() => setMore(false)}>
          Show more
        </ShowMore>
        <Disclosure title="Read and save errors">
          <div className={stack}>
            <ReadState
              read={{
                data: failed ? undefined : 'Growth',
                error: failed ? new Error('Offline') : null,
                refetch: retry,
              }}
            >
              {(name) => <p>{name}</p>}
            </ReadState>
            {failed && <ReadFailure error={new Error('Refresh failed')} onRetry={retry} retained />}
            <Refusal error={Object.assign(new Error('Cannot save'), { reasons: ['The list name is taken.'] })} />
          </div>
        </Disclosure>
      </div>
      <FormDialog
        open={draft !== undefined}
        title="Rename list"
        action="Save"
        pending={false}
        error={null}
        onSubmit={() => {
          if (draft?.trim()) setName(draft.trim())
          setDraft(undefined)
        }}
        onClose={() => setDraft(undefined)}
      >
        <Field label="Name" required value={draft ?? ''} onChange={(event) => setDraft(event.target.value)} />
      </FormDialog>
    </Panel>
  )
}

function States() {
  const [range, setRange] = useState<number | null>(5)
  return (
    <div className={split}>
      <Panel title="Loading">
        <Skeleton label="Loading projection" />
        <Disclosure title="Panel loading">
          <StatSkeleton label="Revenue" />
          <PanelSkeleton plot rows={2} series={2} caption={false} />
        </Disclosure>
        <SectionHeading size="group" title="Inspection" />
        <ChartRanges years={[3, 5, 10]} active={range} choose={setRange} />
        <ChartTooltip
          period="FY2025"
          values={[
            { ...series[0], value: '$51M' },
            { ...series[1], value: '18%' },
            {
              key: 'assumed',
              label: 'Projected',
              swatch: <span aria-hidden className="w-5 shrink-0 border-t-2 border-warn" />,
              value: '$55M',
            },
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
      <Page title="QZRX" meta="Quarry Finch Works" layout="wide" actions={<ButtonLink to="/system">System</ButtonLink>}>
        <CompanyLayout
          current={view === 'growth' ? 'Growth & returns' : 'Overview'}
          subjects={subjects}
          onSearch={() => setSearch(true)}
        >
          <PriceExample />
          <Charts />
        </CompanyLayout>
        <Dialog open={search} title="Search" onClose={() => setSearch(false)}>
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
        <Workflows />
        <States />
      </div>
      <Dialog open={gaps} title="Free cash flow" onClose={() => setGaps(false)}>
        <Notice tone="warn">Capital expenditure was not reported for FY2025.</Notice>
      </Dialog>
    </Page>
  )
}
