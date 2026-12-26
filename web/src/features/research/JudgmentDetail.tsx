import { useRef } from 'react'

import { useConfirmJudgment, useFigureLabels, type JudgmentItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { ExplainControl } from '../explanations/ExplainControl.tsx'
import { Refusal } from '../runs/Refusal.tsx'
import { targetOf } from './anchors.ts'
import { JudgeAction } from './JudgeAction.tsx'
import { LEVEL_WORDS, LevelBadge } from './LevelBadge.tsx'
import { RenewalMark } from './RenewalMark.tsx'
import { sourceName } from './sourceName.ts'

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
    !confirmation.isPending &&
    confirmation.mutate({ ticker, target }, { onSuccess: () => reason.current?.focus() })

  return (
    <>
      {level && (
        <div className="flex flex-wrap items-center gap-x-9">
          <LevelBadge level={level} />
          <ExplainControl label={LEVEL_WORDS[level]} target={{ kind: 'term', entryKind: 'judgment_level', key: level }} />
        </div>
      )}
      <div ref={reason} tabIndex={-1}>
        <p className="leading-reading whitespace-pre-line">{text}</p>
        {sources.length > 0 && (
          <ul aria-label="Sources" className="my-12 grid list-none gap-4 p-0 text-size-note text-muted">
            {sources.map((source, place) => (
              <li key={place}>
                {`${SOURCE_KINDS[source.kind]}: ${sourceName(source, labels)}${source.note && `, ${source.note}`}`}
              </li>
            ))}
          </ul>
        )}
        {needs_renewal ? (
          <RenewalMark restsOn={rests_on} />
        ) : (
          rests_on && <p className="text-size-note text-muted">Rests on {rests_on}</p>
        )}
      </div>
      <div className="mt-14 flex flex-wrap items-start gap-8">
        <JudgeAction ticker={ticker} target={target} title={title} exists onStarted={onStarted} />
        {needs_renewal && (
          <Button
            aria-disabled={confirmation.isPending}
            className="aria-disabled:cursor-default aria-disabled:text-muted"
            onClick={confirm}
          >
            Confirm unchanged
          </Button>
        )}
      </div>
      <Refusal error={confirmation.error} />
    </>
  )
}
