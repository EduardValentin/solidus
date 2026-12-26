import { useEffect, useId, useRef, useState, type ReactNode } from 'react'

import { useQuarterUpdate } from '../../api/quarterUpdate.ts'
import { useActiveRuns, type Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Check } from '../../ui/Check.tsx'
import { dollars } from '../../ui/format.ts'
import { Panel } from '../../ui/Panel.tsx'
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
        aria-label={title}
        onSubmit={(submit) => {
          submit.preventDefault()
          setAsking(true)
        }}
      >
        <Panel title={title} headingRef={heading}>
          <div className="grid gap-4 text-control">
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
                <span className="text-caption text-quiet">{kpis_waiting.map(({ label }) => label).join(', ')}</span>
              </Choice>
            )}
            {annual_report_note && <p className="text-secondary">{annual_report_note}.</p>}
            <p>Budget: {dollars(budget_usd)}, estimated</p>
            <div className="flex flex-wrap justify-end gap-2">
              <Button variant="plain" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" variant="primary">
                Start the update
              </Button>
            </div>
          </div>
        </Panel>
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
    <fieldset className="min-w-0">
      <legend className="font-semibold">{legend}</legend>
      <div className="divide-y divide-rule">{children}</div>
    </fieldset>
  )
}

type ChoiceProps = { label: string; checked: boolean; onChange: () => void; children: ReactNode }

/** One checkbox with what the owner should know before unchecking it. */
function Choice({ children, ...box }: ChoiceProps) {
  const noteId = useId()
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-4">
      <Check {...box} aria-describedby={noteId} />
      <span id={noteId}>{children}</span>
    </div>
  )
}
