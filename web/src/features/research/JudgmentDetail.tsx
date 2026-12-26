import { useRef } from 'react'

import { useConfirmJudgment, useFigureLabels, type JudgmentItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Prose } from '../../ui/Prose.tsx'
import { Status } from '../../ui/Status.tsx'
import { ExplainControl } from '../../explanations/ExplainControl.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { targetOf } from './anchors.ts'
import { JudgeAction } from './JudgeAction.tsx'
import { LEVEL_WORDS } from './levels.ts'
import { RenewalMark } from './RenewalMark.tsx'
import { sourceName } from './sourceName.ts'
import { Text } from '../../ui/Text.tsx'

const SOURCE_KINDS = { figure: 'Figure', document: 'Document', table: 'Table' }

const NO_LABELS: ReadonlyMap<string, string> = new Map()

type Props = { ticker: string; judgment: JudgmentItem; onStarted?: (run: Run) => void }

/** Why a judgment has its level: the reason, its sources, the period it rests on, and what can be asked for. */
export function JudgmentDetail({ ticker, judgment, onStarted }: Props) {
  const { title, level, text, sources = [], needs_renewal, rests_on } = judgment
  const target = targetOf(judgment.item)
  const reason = useRef<HTMLDivElement>(null)
  const confirmation = useConfirmJudgment()
  const cited = sources.some((source) => source.kind === 'figure')
  const { data: labels = NO_LABELS } = useFigureLabels(ticker, cited)

  // The button is gone once the judgment holds again, so the reason takes the focus.
  const confirm = () =>
    !confirmation.isPending && confirmation.mutate({ ticker, target }, { onSuccess: () => reason.current?.focus() })

  return (
    <div className="grid min-w-0 gap-3">
      {level && (
        <div className="flex flex-wrap items-center gap-x-2">
          <Status status={level} />
          <ExplainControl label={LEVEL_WORDS[level]} target={{ kind: 'term', entryKind: 'judgment_level', key: level }} />
        </div>
      )}
      <div ref={reason} tabIndex={-1} className="grid gap-3">
        <Prose>
          <p className="whitespace-pre-line text-ink">{text}</p>
        </Prose>
        {sources.length > 0 && (
          <Text as="ul" aria-label="Sources" kind="quiet">
            {sources.map((source, place) => (
              <li className="mt-1 first:mt-0" key={place}>
                {`${SOURCE_KINDS[source.kind]}: ${sourceName(source, labels)}${source.note && `, ${source.note}`}`}
              </li>
            ))}
          </Text>
        )}
        {needs_renewal ? (
          <RenewalMark restsOn={rests_on} />
        ) : (
          rests_on && (
            <Text kind="quiet" as="p">
              Rests on {rests_on}
            </Text>
          )
        )}
      </div>
      <div className="flex flex-wrap items-start gap-2">
        <JudgeAction ticker={ticker} target={target} title={title} exists onStarted={onStarted} />
        {needs_renewal && (
          <Button pending={confirmation.isPending} onClick={confirm}>
            Confirm unchanged
          </Button>
        )}
      </div>
      <Refusal error={confirmation.error} />
    </div>
  )
}
