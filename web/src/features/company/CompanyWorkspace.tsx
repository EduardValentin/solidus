import { Notebook, NotebookButton } from '../reading/Notebook.tsx'
import { SelectionAction } from '../thread/SelectionAction.tsx'
import { Activity, ChevronDown, ArrowRight, Maximize2, Minimize2, Orbit, X } from 'lucide-react'
import { useContext, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Outlet, useMatch, useParams, useSearchParams } from 'react-router'

import type { QuestionScope } from '../../api/thread.ts'
import { useCompany } from '../../api/companies.ts'
import type { JudgmentItem } from '../../api/research.ts'
import { isActive, useRun, type Run } from '../../api/runs.ts'
import { Button, ButtonLink, IconButton } from '../../ui/Button.tsx'
import { FullScreenDialog } from '../../ui/Dialog.tsx'
import { Menu } from '../../ui/Menu.tsx'
import { useFullScreenAssistant } from '../../ui/useIsPhone.ts'
import { SearchSlot } from '../thread/HistoryFilter.tsx'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { JudgmentDetail } from '../research/JudgmentDetail.tsx'
import { useTitledResearch } from '../research/useTitledResearch.ts'
import { namedRunId } from '../runs/namedRunId.ts'
import { kindName } from '../runs/runTitle.ts'
import { stepName } from '../runs/stepName.ts'
import { SETTLEMENT_QUESTION } from '../thread/passage.ts'
import { CompanyDrafts, useDrafts } from '../thread/Drafts.tsx'
import { Questions, topics } from '../thread/Questions.tsx'
import { AssistantActions } from './AssistantActions.tsx'
import { useRunViews } from './useRunViews.tsx'
import { Workspace, type AssistantView } from './workspace.ts'

export function CompanyWorkspace() {
  const ticker = useParams().ticker!.toUpperCase()
  return <CompanyDrafts key={ticker}><Notebook ticker={ticker}><Desk ticker={ticker} /></Notebook></CompanyDrafts>
}

function Desk({ ticker }: { ticker: string }) {
  const phone = useFullScreenAssistant()
  const reading = useRef<HTMLDivElement>(null)
  const companyDrafts = useDrafts('company')
  const projectionDrafts = useDrafts('projection')
  const [searchSlot, setSearchSlot] = useState<HTMLDivElement | null>(null)
  const [params] = useSearchParams()
  const questions = useMatch('/companies/:ticker/questions')
  const { views, follow, runId, viewRun } = useRunViews(ticker)
  const [view, setView] = useState<AssistantView | null>(namedRunId(params) ? 'activity' : null)
  const [selected, select] = useState<JudgmentItem>()
  const [expanded, setExpanded] = useState(false)
  const [scope, setScope] = useState<QuestionScope>('company')
  const [asked, setAsked] = useState(false)
  const panel = useRef<HTMLElement>(null)
  const opener = useRef<HTMLElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const current = questions && view === 'ask' ? null : view
  useLayoutEffect(() => {
    const element = panel.current
    if (phone || !current || !element) return
    const measure = () => {
      const offset = Math.max(0, element.parentElement!.getBoundingClientRect().top)
      element.style.setProperty('--assistant-offset', offset + 'px')
    }
    measure()
    window.addEventListener('scroll', measure, { passive: true })
    window.addEventListener('resize', measure)
    return () => {
      window.removeEventListener('scroll', measure)
      window.removeEventListener('resize', measure)
    }
  }, [current, phone])

  const changeView = (next: AssistantView) => {
    if (next === 'ask') setAsked(true)
    setView(next)
  }
  const show = (next: AssistantView) => {
    if (!panel.current?.contains(document.activeElement)) opener.current = document.activeElement as HTMLElement
    if (next === current) heading.current?.focus({ preventScroll: true })
    changeView(next)
  }
  const close = () => {
    setView(null)
    setExpanded(false)
    const target = opener.current
    requestAnimationFrame(() => {
      if (target?.isConnected && target.getClientRects().length) target.focus({ preventScroll: true })
      else document.querySelector<HTMLElement>('[data-agent]')?.focus({ preventScroll: true })
    })
  }
  const started = (run: Run) => {
    show('activity')
    follow(run)
  }
  useEffect(() => {
    if (current && !panel.current?.contains(document.activeElement)) heading.current?.focus({ preventScroll: true })
  }, [current, selected])

  useEffect(() => {
    const element = panel.current
    if (phone) return
    const escape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented || document.querySelector('[aria-modal="true"], [data-dialog-body]')) return
      if (!(event.target as Element).closest('details[open], input[type=search]')) close()
    }
    element?.addEventListener('keydown', escape)
    return () => element?.removeEventListener('keydown', escape)
  }, [phone])

  const options: { label: string; value: AssistantView }[] = []
  if (!questions) options.push({ label: 'Ask', value: 'ask' })
  options.push({ label: 'Actions', value: 'actions' })
  if (selected) options.push({ label: 'Judgment', value: 'judgment' })
  options.push({ label: 'Activity', value: 'activity' })

  const viewsMenu = options.flatMap(({ label, value }) => value === 'ask'
    ? topics.map((topic) => ({
        label: topic.label,
        selected: current === 'ask' && scope === topic.value,
        onSelect: () => {
          setScope(topic.value)
          changeView('ask')
        },
      }))
    : [{ label, selected: current === value, onSelect: () => changeView(value) }])

  return (
    <Workspace value={{
      view: current,
      ask: (target, about) => {
        setScope(target)
        show('ask')
        if (!about) return
        opener.current = about.from
        const drafts = target === 'company' ? companyDrafts : projectionDrafts
        drafts.reply[1](undefined)
        drafts.subject[1](about.subject)
        if (target === 'projection' && !about.passage) drafts.question[1]((draft) => draft || SETTLEMENT_QUESTION)
        requestAnimationFrame(() => panel.current?.querySelector('textarea')?.focus())
      },
      activity: () => show('activity'),
      inspect: (item) => {
        select(item)
        show('judgment')
      },
      follow: started,
      viewRun: (id) => {
        show('activity')
        viewRun(id)
      },
      runId,
    }}>
      <div ref={reading} className={current && !phone ? 'agent-split' : undefined}>
        <SelectionAction list={reading} /><div className="min-w-0"><Outlet /></div>
        <FullScreenDialog
          enabled={phone}
          open={!!current}
          label="Research assistant"
          onClose={close}
          initialFocus={current === 'ask' && scope === 'projection' && projectionDrafts.subject[0]
            ? () => panel.current?.querySelector('textarea')
            : undefined}
        >
          <aside
            ref={panel}
            hidden={!current}
            aria-label="Research assistant"
            className="agent-pane"
            data-fullscreen={phone || undefined}
            data-expanded={expanded || undefined}
          >
            {phone ? (
              <header className="flex items-center gap-1 border-b border-rule px-3 py-1">
                <h2 ref={heading} tabIndex={-1} className="min-w-0 flex-1">
                  <Menu
                    title="Research assistant"
                    trigger={
                      <Button variant="plain" className="-ml-2 w-fit" icon={Orbit} trailing={ChevronDown}>
                        <span className="font-semibold text-ink">{ticker}</span>
                        {viewsMenu.find((item) => item.selected)?.label}
                      </Button>
                    }
                    items={viewsMenu}
                  />
                </h2>
                <div className="ml-auto" ref={setSearchSlot} />
                <IconButton label="Close assistant" icon={X} onClick={close} />
              </header>
            ) : (
              <div className="grid gap-4 border-b border-rule px-5 py-4">
                <header className="flex min-w-0 items-center gap-2">
                  <Orbit aria-hidden size={20} className="text-accent" />
                  <h2 ref={heading} tabIndex={-1} className="text-heading font-semibold">
                    Research assistant
                  </h2>
                  <span className="text-control font-medium text-secondary">{ticker}</span>
                  <div className="ml-auto flex items-center gap-1">
                    <IconButton
                      className="wide:hidden"
                      label={expanded ? 'Reduce assistant' : 'Expand assistant'}
                      icon={expanded ? Minimize2 : Maximize2}
                      onClick={() => setExpanded(!expanded)}
                    />
                    <IconButton label="Close assistant" icon={X} onClick={close} />
                  </div>
                </header>
                <SegmentedControl equal label="Assistant view" options={options} value={current} onChange={show} />
              </div>
            )}
            <SearchSlot value={current === 'ask' ? searchSlot : null}>
              <div hidden={current !== 'ask'} className="min-h-0 min-w-0">
                {asked && !questions && <Conversation ticker={ticker} scope={scope} onChange={setScope} />}
              </div>
            </SearchSlot>
            {current === 'actions' && (
              <div className="min-h-0 overflow-y-auto overscroll-contain p-4 medium:p-5">
                <AssistantActions ticker={ticker} />
              </div>
            )}
            <div hidden={current !== 'activity'} className="min-h-0 overflow-y-auto overscroll-contain p-4 medium:p-5">
              {views}
              {!views.length && <p className="mb-4 text-secondary">No active runs.</p>}
              <ButtonLink variant="plain" to="/runs" trailing={ArrowRight}>All runs</ButtonLink>
            </div>
            {current === 'judgment' && selected && (
              <div key={selected.item} role="dialog" aria-label={selected.title} className="min-h-0 overflow-y-auto overscroll-contain p-4 medium:p-5">
                <SelectedJudgment ticker={ticker} selected={selected} onStarted={started} />
              </div>
            )}
          </aside>
        </FullScreenDialog>
      </div>
    </Workspace>
  )
}

function Conversation({ ticker, scope, onChange }: { ticker: string; scope: QuestionScope; onChange: (scope: QuestionScope) => void }) {
  const { data } = useCompany(ticker)
  return data?.loaded_at ? <Questions ticker={ticker} scope={scope} onChange={onChange} docked /> : <p className="p-5">{ticker} data required.</p>
}

function SelectedJudgment({ ticker, selected, onStarted }: { ticker: string; selected: JudgmentItem; onStarted: (run: Run) => void }) {
  const { items } = useTitledResearch(ticker)
  const item = items?.find((each): each is JudgmentItem => each.kind === 'judgment' && each.item === selected.item)
  if (items && (!item || item.state !== 'passed')) {
    return <p>No judgment for {selected.title}.</p>
  }
  return (
    <>
      <h3 className="mb-4 text-section font-semibold">{selected.title}</h3>
      <JudgmentDetail ticker={ticker} judgment={item ?? selected} onStarted={onStarted} />
    </>
  )
}

export function AssistantControls() {
  const desk = useContext(Workspace)
  const questions = useMatch('/companies/:ticker/questions')
  const { data: run } = useRun(desk?.runId)
  if (!desk) return null
  const step = run?.steps.find((each) => each.status === 'running')
  const activity = run ? `${kindName(run.kind)} · ${isActive(run) && step ? stepName(step) : run.status_label}` : 'Activity'
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-2">
      <NotebookButton />
      {(run || questions) && (
        <Button data-agent aria-label={activity} aria-expanded={desk.view === 'activity'} variant="plain" icon={Activity} onClick={desk.activity}>
          <span role="status">{activity}</span>
        </Button>
      )}
      {!questions && (
        <Button data-agent aria-expanded={desk.view === 'ask'} variant="plain" icon={Orbit} onClick={() => desk.ask('company')}>Ask</Button>
      )}
    </div>
  )
}
