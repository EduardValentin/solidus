import { useEffect, useId, useRef, useState, type ReactNode } from 'react'

import { useQuarterUpdate } from '../../api/quarterUpdate.ts'
import { useActiveRuns, type Run } from '../../api/runs.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { Button } from '../../ui/Button.tsx'
import { Checkbox } from '../../ui/Checkbox.tsx'
import { dollars } from '../../ui/format.ts'
import { RenewalMark } from '../research/RenewalMark.tsx'
import { StateMark } from '../research/StateMark.tsx'
import { useTitledResearch } from '../research/useTitledResearch.ts'
import { StartRunDialog } from '../runs/StartRunDialog.tsx'
import { KPIS, updateRequest, updateTitle } from './request.ts'

type Props = { ticker: string; onStarted: (run: Run) => void; onClose: () => void }

/** Chooses what an update for a new quarter renews, all of it at first, and starts it. Mounted while it is open. */
export function QuarterUpdateChecklist({ ticker, onStarted, onClose }: Props) {
  const { data: update } = useQuarterUpdate(ticker)
  const { data: active } = useActiveRuns(ticker)
  const { items } = useTitledResearch(ticker)
  const [unchecked, setUnchecked] = useState<ReadonlySet<string>>(new Set())
  const [asking, setAsking] = useState(false)
  const heading = useRef<HTMLHeadingElement>(null)
  const headingId = useId()

  useEffect(() => heading.current?.focus(), [])

  // A run hides the form as it hides the offer, but not the dialog of the start that is being confirmed.
  if (!update?.offered || (active?.length !== 0 && !asking)) return null

  const { sections, judgments, kpis_waiting, annual_report_note, budget_usd } = update
  const title = updateTitle(update)
  const titleOf = (target: string) => items?.find(({ item }) => item === `judgment:${target}`)?.title
  const choice = (name: string) => ({
    checked: !unchecked.has(name),
    onChange: () => setUnchecked((held) => (held.has(name) ? without(held, name) : new Set([...held, name]))),
  })

  return (
    <>
      <form
        aria-labelledby={headingId}
        className={boxStyle}
        onSubmit={(submit) => {
          submit.preventDefault()
          setAsking(true)
        }}
      >
        <h2 ref={heading} id={headingId} tabIndex={-1} className="mt-0 mb-14 focus:outline-none">
          {title}
        </h2>
        {sections.length > 0 && (
          <Choices legend="Sections">
            {sections.map(({ key, title: name, why, rests_on }) => (
              <Choice key={key} label={name} {...choice(key)}>
                {why === 'new' ? <StateMark state="missing" /> : <RenewalMark restsOn={rests_on} />}
              </Choice>
            ))}
          </Choices>
        )}
        {judgments.length > 0 && (
          <Choices legend="Judgments">
            {judgments.map(({ target, title: name, rests_on }) => (
              <Choice key={target} label={titleOf(target) ?? name} {...choice(target)}>
                <RenewalMark restsOn={rests_on} />
              </Choice>
            ))}
          </Choices>
        )}
        {kpis_waiting.length > 0 && (
          <Choice label={kpiWords(kpis_waiting.length)} {...choice(KPIS)}>
            <span className="text-size-note text-muted">{kpis_waiting.map(({ label }) => label).join(', ')}</span>
          </Choice>
        )}
        {annual_report_note && <p className="my-8 text-size-note text-muted">{annual_report_note}.</p>}
        <p className="my-8">Budget: {dollars(budget_usd)}, estimated</p>
        <div className="mt-14 flex flex-wrap gap-9">
          <Button type="submit">Start the update</Button>
          <Button variant="plain" className="px-14" onClick={onClose}>
            Cancel
          </Button>
        </div>
      </form>
      {asking && (
        <StartRunDialog
          title={title}
          sentence={`The service refreshes ${ticker}, reads the KPIs it can by rule, and starts agents only for what is checked.`}
          kind="quarter_update"
          company={ticker}
          request={updateRequest(update, unchecked)}
          onStarted={onStarted}
          onClose={() => setAsking(false)}
        />
      )}
    </>
  )
}

const without = (held: ReadonlySet<string>, name: string) => new Set([...held].filter((each) => each !== name))

const kpiWords = (count: number) => (count === 1 ? 'Read the 1 KPI that waits' : `Read the ${count} KPIs that wait`)

function Choices({ legend, children }: { legend: string; children: ReactNode }) {
  return (
    <fieldset className="m-0 mb-14 min-w-0 border-0 p-0">
      <legend className="p-0 text-size-note font-label text-muted">{legend}</legend>
      {children}
    </fieldset>
  )
}

type ChoiceProps = { label: string; checked: boolean; onChange: () => void; children: ReactNode }

/** One checkbox with what the owner should know before unchecking it. */
function Choice({ children, ...box }: ChoiceProps) {
  const noteId = useId()
  return (
    <div className="flex flex-wrap items-center gap-x-14 py-4">
      <Checkbox {...box} aria-describedby={noteId} />
      <span id={noteId}>{children}</span>
    </div>
  )
}
