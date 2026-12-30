import {
  ArrowRightLeft,
  BookOpen,
  CalendarClock,
  ChartLine,
  ChartNoAxesCombined,
  ChartPie,
  Ellipsis,
  LayoutGrid,
  MessagesSquare,
  PanelsTopLeft,
  RefreshCw,
  Star,
  StarOff,
  Table2,
  Users,
  Wallet,
} from 'lucide-react'
import { useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router'

import { ApiError } from '../../api/client.ts'
import {
  isCollecting,
  useCompany,
  useJob,
  useRequestRefresh,
  useSetFavourite,
  type CompanyStatus,
} from '../../api/companies.ts'
import { useLayout, type PanelLine } from '../../api/panels.ts'
import { useQuarterUpdate } from '../../api/quarterUpdate.ts'
import { updateTitle } from '../quarter-update/request.ts'
import { OpenGaps } from '../../panels/frame/PanelNotes.tsx'
import { useActiveRuns, type Run } from '../../api/runs.ts'
import { Button, ButtonLink, IconButton } from '../../ui/Button.tsx'
import { Menu, type MenuItem } from '../../ui/Menu.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Page } from '../../ui/Page.tsx'
import { CompanyLayout,type Subject } from './CompanyLayout.tsx'
import { SearchDialog } from './SearchDialog.tsx'
import { Gaps } from './Gaps.tsx'
import { tabsOf } from './pageTabs.ts'
import { Workspace } from './workspace.ts'
import { StatusBanner } from './StatusBanner.tsx'

const icons = {
  overview: LayoutGrid,
  'growth-returns': ChartNoAxesCombined,
  'cash-debt': Wallet,
  'sales-mix': ChartPie,
  statements: Table2,
  peers: Users,
  insiders: ArrowRightLeft,
}

type Props = {
  ticker: string
  current: string
  controls?: ReactNode
  children: ReactNode | ((company: CompanyStatus | undefined) => ReactNode)
  onFind?: (line: PanelLine) => void
  onStarted?: (run: Run) => void
  update?: () => void
}

export function CompanyFrame({ ticker, current, controls, children, onFind, onStarted, update }: Props) {
  const workspace = useContext(Workspace)
  const company = useCompany(ticker)
  const layout = useLayout(ticker)
  const favourite = useSetFavourite()
  const refresh = useRequestRefresh(ticker)
  const { data: job } = useJob(refresh.data?.id ?? null)
  const navigate = useNavigate()
  const location = useLocation()
  const [gaps, setGaps] = useState(false)
  const actions = useRef<HTMLButtonElement>(null)
  const findButton = useRef<HTMLButtonElement>(null)
  const [finding, setFinding] = useState(false)
  const pathname = '/companies/' + ticker
  const { search, hash } =
    location.pathname.toLowerCase() === pathname.toLowerCase() ? location : { search: '', hash: '' }
  const tabs = layout.data ? tabsOf(layout.data) : []
  const subjects: Subject[] = [
    ...tabs.map(({ key, label }) => ({ label, to: { pathname, search, hash: key }, icon: icons[key] })),
    { label: 'Research', icon: BookOpen, to: pathname + '/research', divider: true },
    { label: 'Questions', icon: MessagesSquare, to: pathname + '/questions' },
    { label: 'Projection', icon: ChartLine, to: pathname + '/projection' },
  ]
  useEffect(() => {
    if (location.state?.focus === 'arrange') actions.current?.focus()
  }, [location.state])

  const data = company.data
  if (!data && company.error instanceof ApiError && company.error.status === 404) {
    return (
      <Page title={ticker}>
        <Notice tone="loss" action={<ButtonLink to="/">Companies</ButtonLink>}>
          {company.error.message}
        </Notice>
      </Page>
    )
  }

  const items: MenuItem[] = []
  if (data) {
    items.push(
      {
        label: data.favourite ? 'Remove favourite' : 'Favourite',
        icon: data.favourite ? StarOff : Star,
        unavailable: favourite.isPending,
        onSelect: () =>
          favourite.mutate({ ticker, favourite: !data.favourite }, { onSuccess: () => void company.refetch() }),
      },
      {
        label: 'Refresh',
        icon: RefreshCw,
        unavailable: refresh.isPending || data.jobs.some(isCollecting),
        onSelect: () => refresh.mutate(),
      },
    )
  }
  items.push({ label: 'Arrange panels', icon: PanelsTopLeft, to: { pathname: pathname + '/arrange', search, hash } })

  const trigger = <IconButton ref={actions} label="Company actions" icon={Ellipsis} />
  return (
    <Page
      layout="wide"
      title={ticker}
      meta={data?.name}
      actions={
        <>
          {data && (
            <Gaps
              open={gaps}
              setOpen={setGaps}
              company={data}
              onStarted={onStarted ?? workspace?.follow ?? ((run) => navigate(pathname + '?run=' + run.id))}
            />
          )}
          <Menu
            title="Company actions"
            trigger={trigger}
            items={items}
            header={
              update && data?.loaded_at
                ? (close) => (
                    <UpdateAction
                      ticker={ticker}
                      onChoose={() => {
                        close()
                        update()
                      }}
                    />
                  )
                : undefined
            }
          />
        </>
      }
    >
      {data && <StatusBanner company={data} />}
      {company.error && (
        <ReadFailure what="The status" error={company.error} onRetry={company.refetch} retained={!!data} />
      )}
      {favourite.error && <Notice tone="loss">{favourite.error.message}</Notice>}
      {(refresh.error || job?.status === 'failed') && (
        <Notice tone="loss" action={<Button onClick={() => refresh.mutate()}>Try again</Button>}>
          The refresh failed: {refresh.error?.message ?? job?.error}
        </Notice>
      )}
      <CompanyLayout
        name={data?.name ?? undefined}
        searchRef={findButton}
        current={current}
        subjects={subjects}
        controls={controls}
        onSearch={() => setFinding(true)}
      >
        <OpenGaps value={data?.gaps?.groups.length ? () => setGaps(true) : undefined}>
          {typeof children === 'function' ? children(data) : children}
        </OpenGaps>
      </CompanyLayout>
      {finding && (
        <SearchDialog
          trigger={findButton}
          ticker={ticker}
          tabs={tabs}
          onClose={() => setFinding(false)}
          onChoose={onFind ?? ((line) => navigate({ pathname, hash: line.tab }, { state: { figure: line } }))}
        />
      )}
    </Page>
  )
}

function UpdateAction({ ticker, onChoose }: { ticker: string; onChoose: () => void }) {
  const { data: offer } = useQuarterUpdate(ticker)
  const { data: active } = useActiveRuns(ticker)
  if (!offer?.offered || active?.length !== 0) return null
  return (
    <Button icon={CalendarClock} variant="plain" onClick={onChoose}>
      {updateTitle(offer)}
    </Button>
  )
}
